# metricas de ranking, concentracion e incertidumbre (ADR-010)
#
# cada lunes de evaluacion trae todas sus consultas contra todos sus candidatos, ordenadas por (qi, ci), asi que los
# puntajes de un modelo se pueden poner como una matriz consultas x candidatos. los empates se rompen por item_key
# (el orden de ci), para que el ranking sea determinista.

import os

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

K = (5, 10, 20)
SEGMENTOS = ["con_historial", "actividad", "mype_estado", "region"]


def leer_lunes(ruta, columnas=None):
    return pq.read_table(ruta, columns=columnas).to_pandas()


def matriz(df, valores):
    if len(df) == 0:
        raise ValueError("el lunes no tiene filas: no se puede formar la rejilla (qi, ci)")
    nq, nc = int(df["qi"].max()) + 1, int(df["ci"].max()) + 1
    if len(df) != nq * nc:
        raise ValueError(f"el lunes no tiene todas las consultas contra todos los candidatos ({len(df)} != {nq}x{nc})")
    # el contrato es la rejilla completa ordenada por (qi, ci): las consultas en orden 0..nq-1, cada una repetida
    # nc veces, y los candidatos 0..nc-1 en orden dentro de cada consulta (qi == repeat(range(nq), nc), ci ==
    # tile(range(nc), nq)). el conteo nq*nc no basta (dictamen G1): bloques permutados (qi = 1,1,0,0) o una consulta
    # ausente y otra repetida (qi = 0,0,2,2,2,2) conservan el tamanio y asignan un puntaje al candidato equivocado.
    qm = np.asarray(df["qi"]).reshape(nq, nc)
    cm = np.asarray(df["ci"]).reshape(nq, nc)
    if not ((qm == np.arange(nq)[:, None]).all() and (cm == np.arange(nc)).all()):
        raise ValueError("las filas no forman la rejilla (qi, ci) completa y ordenada: hay duplicados, faltantes o estan permutadas")
    return np.asarray(valores).reshape(nq, nc)


def metricas_lunes(df, puntaje, kmax=max(K)):
    # devuelve las metricas por consulta y los indices (ci) del top-kmax de cada consulta
    S = matriz(df, puntaje).astype(np.float64)
    L = matriz(df, df["label"].to_numpy()).astype(np.float64)
    G = L + matriz(df, df["gano"].to_numpy())
    top = np.argsort(-S, axis=1, kind="stable")[:, :kmax]
    filas = np.arange(S.shape[0])[:, None]
    rel, gan = L[filas, top], G[filas, top]
    desc = 1.0 / np.log2(np.arange(2, kmax + 2))
    acum = np.concatenate([[0.0], np.cumsum(desc)])
    n_pos = L.sum(axis=1)
    ideal_g = -np.sort(-G, axis=1)[:, :kmax]
    actores = df["actor_id"].to_numpy()[:: S.shape[1]]
    out = {"actor_id": actores, "n_pos": n_pos.astype(int), "n_gano": (G - L).sum(axis=1).astype(int)}
    for k in K:
        kk = min(k, top.shape[1])   # si hay menos candidatos que k, la lista es mas corta
        d = (rel[:, :kk] * desc[:kk]).sum(axis=1)
        ideal = acum[np.minimum(n_pos, kk).astype(int)]
        hits = rel[:, :kk].sum(axis=1)
        prec_acum = np.cumsum(rel[:, :kk], axis=1) / np.arange(1, kk + 1)
        out[f"ndcg@{k}"] = np.divide(d, ideal, out=np.zeros_like(d), where=ideal > 0)
        out[f"precision@{k}"] = hits / k
        out[f"recall@{k}"] = np.divide(hits, n_pos, out=np.zeros_like(hits), where=n_pos > 0)
        out[f"hitrate@{k}"] = (hits > 0).astype(float)
        out[f"map@{k}"] = np.divide((prec_acum * rel[:, :kk]).sum(axis=1), np.minimum(n_pos, k),
                                    out=np.zeros_like(d), where=n_pos > 0)
        dg = (gan[:, :kk] * desc[:kk]).sum(axis=1)
        ig = (ideal_g[:, :kk] * desc[:kk]).sum(axis=1)
        out[f"ndcg_gano@{k}"] = np.divide(dg, ig, out=np.zeros_like(dg), where=ig > 0)
    return pd.DataFrame(out), top


class Exposicion:
    # junta los top-10 de un corte para medir cobertura, concentracion, diversidad y novedad (H-10)
    def __init__(self):
        self.items, self.entidades, self.catalogo, self.ent_catalogo = [], [], set(), set()
        self.diversidad, self.novedad = [], []

    def agregar(self, df, top, k=10):
        nc = int(df["ci"].max()) + 1
        primeras = df.iloc[:nc]
        item = primeras["item_key"].to_numpy()
        ent = primeras["codigo_entidad"].to_numpy()
        grupo = primeras["grupo"].to_numpy()
        self.catalogo.update(item)
        self.ent_catalogo.update(x for x in ent if x is not None)
        t = top[:, :k]
        self.items.append(item[t].ravel())
        self.entidades.append(ent[t].ravel())
        self.diversidad.append(np.array([len(set(g)) / k for g in grupo[t]]))
        nuevo = matriz(df, (df["x_grupo_n"].to_numpy() == 0))
        con_hist = matriz(df, df["p_con_historial"].to_numpy())[:, 0] > 0
        filas = np.arange(t.shape[0])[:, None]
        self.novedad.append(nuevo[filas, t].mean(axis=1)[con_hist])

    def resumen(self):
        items = pd.Series(np.concatenate(self.items)).value_counts()
        ents = pd.Series(np.concatenate(self.entidades)).value_counts()
        expo_items = np.concatenate([items.to_numpy(), np.zeros(len(self.catalogo) - len(items))])
        expo_ents = np.concatenate([ents.to_numpy(), np.zeros(max(0, len(self.ent_catalogo) - len(ents)))])
        return {"cobertura@10": len(items) / len(self.catalogo), "gini_items@10": gini(expo_items),
                "gini_entidades@10": gini(expo_ents), "top1pct_items@10": top_share(expo_items, 0.01),
                "diversidad@10": float(np.concatenate(self.diversidad).mean()),
                "novedad@10": float(np.concatenate(self.novedad).mean())}


def gini(x):
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    if n == 0 or x.sum() == 0:
        return 0.0
    return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))


def top_share(x, frac):
    x = np.sort(np.asarray(x, dtype=float))[::-1]
    n = max(1, int(round(len(x) * frac)))
    return float(x[:n].sum() / x.sum()) if x.sum() else 0.0


def medias_bootstrap(valores, grupos, B=1000, semilla=0):
    # medias remuestreando grupos (proveedores) con todas sus consultas
    valores = np.asarray(valores, dtype=float)
    codigos, idx = np.unique(np.asarray(grupos), return_inverse=True)
    suma = np.bincount(idx, weights=valores)
    cuenta = np.bincount(idx).astype(float)
    rng = np.random.default_rng(semilla)
    w = rng.multinomial(len(codigos), np.full(len(codigos), 1 / len(codigos)), size=B)
    return valores, codigos, (w @ suma) / (w @ cuenta)


def bootstrap(valores, grupos, B=1000, semilla=0):
    # media e intervalo del 95 % remuestreando grupos (proveedores) con todas sus consultas
    valores, codigos, medias = medias_bootstrap(valores, grupos, B, semilla)
    return {"media": float(valores.mean()), "ic95": [float(np.quantile(medias, 0.025)), float(np.quantile(medias, 0.975))],
            "n_consultas": int(len(valores)), "n_proveedores": int(len(codigos))}


def bootstrap_niveles(valores, grupos, niveles=(0.95,), B=10_000, semilla=0):
    # el mismo bootstrap a varios niveles de confianza, para corregir por multiplicidad cuando un corte se
    # mira mas de una vez (ADR-014). no reemplaza a bootstrap(): se reporta al lado
    valores, codigos, medias = medias_bootstrap(valores, grupos, B, semilla)
    out = {"media": float(valores.mean()), "n_consultas": int(len(valores)),
           "n_proveedores": int(len(codigos)), "B": B}
    for nivel in niveles:
        a = (1 - nivel) / 2
        out[f"ic{nivel * 100:g}"] = [float(np.quantile(medias, a)), float(np.quantile(medias, 1 - a))]
    return out


RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def segmentos(rol="evaluacion", datos=RAIZ):
    # segmentos as-of de cada consulta de ese rol (data/gold/consultas.parquet)
    gold = os.path.join(datos, "data", "gold", "consultas.parquet").replace("\\", "/")
    return duckdb.connect().execute(f"""select actor_id, lunes, corte, {', '.join(SEGMENTOS)}
                                        from read_parquet('{gold}') where rol = $rol""", {"rol": rol}).df()


def resumen_modelo(por_consulta, metricas=("ndcg@10", "precision@10", "recall@10", "hitrate@10", "map@10",
                                         "ndcg_gano@10", "ndcg@5", "ndcg@20")):
    # por corte: media e intervalo de cada metrica; por segmento: ndcg@10 sumando los cortes de prueba
    out = {}
    prueba = por_consulta[por_consulta["corte"] != "V"]
    for corte, d in list(por_consulta.groupby("corte")) + [("prueba", prueba)]:
        if len(d):
            out[corte] = {m: bootstrap(d[m], d["actor_id"]) for m in metricas}
    seg = {}
    for s in SEGMENTOS:
        for valor, d in prueba.groupby(s):
            seg[f"{s}={valor}"] = bootstrap(d["ndcg@10"], d["actor_id"])
    out["segmentos_prueba"] = seg
    return out


def comparar(a, b, metrica="ndcg@10"):
    # diferencia pareada a - b por consulta, por corte y sumando los cortes de prueba, con su intervalo.
    # la union exige las mismas claves unicas en ambos lados (dictamen G2): una clave (corte, lunes, actor_id)
    # ausente o duplicada hace fallar la comparacion en vez de omitir o multiplicar consultas en silencio.
    llave = ["corte", "lunes", "actor_id"]
    for nombre, d in (("a", a), ("b", b)):
        dup = d.duplicated(llave)
        if dup.any():
            raise ValueError(f"'{nombre}' tiene {int(dup.sum())} claves (corte, lunes, actor_id) duplicadas")
    m = a[llave + [metrica]].merge(b[llave + [metrica]], on=llave, suffixes=("_a", "_b"),
                                   how="outer", validate="one_to_one", indicator=True)
    sin_par = m["_merge"] != "both"
    if sin_par.any():
        solo_a = int((m["_merge"] == "left_only").sum())
        solo_b = int((m["_merge"] == "right_only").sum())
        raise ValueError(f"las claves de 'a' y 'b' no coinciden: {solo_a} solo en 'a', {solo_b} solo en 'b'")
    m = m.drop(columns="_merge")
    m["dif"] = m[f"{metrica}_a"] - m[f"{metrica}_b"]
    out = {}
    for corte, d in list(m.groupby("corte")) + [("prueba", m[m["corte"] != "V"])]:
        r = bootstrap(d["dif"], d["actor_id"])
        base = d[f"{metrica}_b"].mean()
        r.update({"a": float(d[f"{metrica}_a"].mean()), "b": float(base),
                  "relativa": float(d["dif"].mean() / base) if base else None})
        out[corte] = r
    return out
