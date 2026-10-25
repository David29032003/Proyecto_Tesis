# M3: modelo de dos torres (ADR-007, ADR-010)
#
# uso: python ml/experimento.py m3
#
#   torre del item:      texto (svd de 64), grupo de rubro, entidad, departamento, familia del proceso, objeto,
#                        monto y reconvocatoria -> vector de dim (32 o 64, se elige en V)
#   torre del proveedor: promedio de la torre del item sobre sus ultimas 50 ofertas conocidas en t (regla v1)
#                        + su perfil as-of -> vector de dim
#   puntaje:             producto punto (con temperatura), entrenado con softmax sobre los candidatos de cada
#                        consulta de entrenamiento (sus positivos y 100 al azar), con el mismo filtro de M2
#
# la grilla (dimension y dropout) se elige con V. el criterio de adopcion frente a M2 es el del ADR-007.

import json, os, sys, time

import duckdb
import numpy as np
import pandas as pd
import torch
from torch import nn

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import evaluacion as ev  # noqa: E402
import experimento as ex  # noqa: E402
import features as ft  # noqa: E402
import modelos as mo  # noqa: E402
import protocolo  # noqa: E402

PERFIL = ["p_log_ofertas", "p_log_ofertas_365", "p_log_ganadas", "p_tasa_exito", "p_log_dias_ultima",
          "p_log_antiguedad", "p_log_n_cubso", "p_log_n_entidades", "p_n_departamentos", "p_frac_bienes",
          "p_con_historial", "p_monto_mediana", "p_mype_acreditada", "p_mype_condicion", "p_no_mype_ventas"]
HISTORIAL = 50
GRILLA = [{"dim": d, "dropout": p} for d in (32, 64) for p in (0.0, 0.2)]
EPOCAS, PACIENCIA, LOTE, LR = 8, 2, 128, 1e-3


class Catalogo:
    # atributos fijos de todos los items (se ven al publicar) y el historial de cada consulta
    def __init__(self, datos=ex.RAIZ):
        silver = os.path.join(datos, "data", "silver").replace("\\", "/")
        gold = os.path.join(datos, "data", "gold").replace("\\", "/")
        con = duckdb.connect()
        con.execute("set enable_progress_bar=false")
        corte = protocolo.INICIO_PRIMER_CORTE
        familias = ", ".join(f"('{f}', {k + 1})" for k, f in enumerate(ft.FAMILIAS_PROCESO))
        it = con.execute(f"""
            with i as (select i.*, t.fila, t.grupo from read_parquet('{silver}/items.parquet') i
                       join read_parquet('{gold}/texto/items_indice.parquet') t using (item_key)),
            ent as (select codigo_entidad, row_number() over (order by codigo_entidad) as k
                    from (select distinct codigo_entidad from i where visible_desde < date '{corte}')),
            dep as (select departamento, row_number() over (order by departamento) as k
                    from (select distinct departamento from i where departamento is not null))
            select i.fila, i.item_key, i.grupo, coalesce(ent.k, 0) as ent, coalesce(dep.k, 0) as dep,
                coalesce(f.k, 0) as fam, (i.objeto = 'Bien')::integer as bien,
                coalesce(ln(nullif(greatest(i.monto_referencial_soles, 0), 0)), 0) as lmonto,
                (coalesce(i.n_convocatoria, 1) > 1)::integer as reconv
            from i left join ent using (codigo_entidad) left join dep using (departamento)
            left join (values {familias}) f(f, k) on f.f = i.familia_proceso
            order by i.fila""").df()
        self.fila = dict(zip(it["item_key"], it["fila"]))
        self.svd = torch.from_numpy(np.load(f"{gold}/texto/items_svd.npy"))
        self.cat = torch.from_numpy(it[["grupo", "ent", "dep", "fam"]].to_numpy(np.int64))
        lm = it["lmonto"].to_numpy(np.float32)
        lm = np.where(lm > 0, (lm - 11.5) / 2.0, 0).astype(np.float32)
        self.num = torch.from_numpy(np.stack([it["bien"].to_numpy(np.float32), lm,
                                              it["reconv"].to_numpy(np.float32)], axis=1))
        self.tamanos = (300, int(it["ent"].max()) + 1, int(it["dep"].max()) + 1, len(ft.FAMILIAS_PROCESO) + 1)
        self.historial = self.armar_historial(gold)

    def armar_historial(self, gold):
        # ultimas 50 ofertas conocidas en t de cada (proveedor, lunes) con consultas, con la misma macro de oro
        con = duckdb.connect()
        con.execute("set enable_progress_bar=false")
        for t in ["interacciones", "candidatos", "elegibilidad"]:
            con.execute(f"create table {t} as select * from read_parquet('{gold}/{t}.parquet')")
        con.execute(open(os.path.join(RAIZ, "pipelines", "asof_oro.sql"), encoding="utf-8").read())
        con.execute(f"create table q as select distinct actor_id, lunes from read_parquet('{gold}/consultas.parquet')")
        hist = {}
        for (t,) in con.execute("select distinct lunes from q order by 1").fetchall():
            filas = con.execute("""
                select x.actor_id, list(x.item_key order by x.event_time desc, x.item_key)[1:60] as items
                from interacciones_conocidas($t, 'v1') x
                where x.nivel = 'postulo' and x.actor_id in (select actor_id from q where lunes = $t)
                group by 1""", {"t": t}).fetchall()
            for actor, items in filas:
                # se saltan las ofertas a items que no estan en plata (1.4 %), igual que el join de ml/features.py
                hist[(actor, pd.Timestamp(t))] = [self.fila[i] for i in items if i in self.fila][:HISTORIAL]
        return hist

    def historial_de(self, actores, lunes):
        h = np.full((len(actores), HISTORIAL), -1, dtype=np.int64)
        for k, (a, t) in enumerate(zip(actores, lunes)):
            x = self.historial.get((a, pd.Timestamp(t)), [])
            h[k, :len(x)] = x
        return torch.from_numpy(h)


class DosTorres(nn.Module):
    def __init__(self, tamanos, n_perfil, dim=64, dropout=0.0):
        super().__init__()
        self.emb = nn.ModuleList([nn.Embedding(n, e) for n, e in zip(tamanos, (16, 16, 4, 4))])
        entrada = 64 + 16 + 16 + 4 + 4 + 3
        self.item = nn.Sequential(nn.Linear(entrada, 128), nn.ReLU(), nn.Dropout(dropout), nn.Linear(128, dim))
        self.prov = nn.Sequential(nn.Linear(dim + n_perfil, 128), nn.ReLU(), nn.Dropout(dropout), nn.Linear(128, dim))
        self.escala = nn.Parameter(torch.tensor(10.0))

    def torre_item(self, cat, svd, num):
        x = torch.cat([svd] + [e(cat[..., k]) for k, e in enumerate(self.emb)] + [num], dim=-1)
        return nn.functional.normalize(self.item(x), dim=-1)

    def torre_proveedor(self, hist_vec, mascara, perfil):
        n = mascara.sum(dim=1, keepdim=True).clamp(min=1)
        media = (hist_vec * mascara.unsqueeze(-1)).sum(dim=1) / n
        return nn.functional.normalize(self.prov(torch.cat([media, perfil], dim=-1)), dim=-1)


def codificar_items(modelo, cat_, filas):
    idx = filas.clamp(min=0)
    return modelo.torre_item(cat_.cat[idx], cat_.svd[idx], cat_.num[idx])


def vectores_proveedor(modelo, cat_, hist, perfil):
    mascara = (hist >= 0).float()
    hv = codificar_items(modelo, cat_, hist)
    return modelo.torre_proveedor(hv, mascara, perfil)


def preparar(df, cat_, media=None, desv=None):
    # una fila por consulta: filas de sus candidatos, etiquetas, historial y perfil normalizado
    grupos = df.groupby("grupo_q", sort=False)
    primera = grupos.head(1)
    perfil = primera[PERFIL].astype(np.float32).fillna(0).to_numpy()
    if media is None:
        media, desv = perfil.mean(axis=0), perfil.std(axis=0) + 1e-6
    perfil = torch.from_numpy((perfil - media) / desv)
    hist = cat_.historial_de(primera["actor_id"].to_numpy(), pd.to_datetime(primera["lunes"]).to_numpy())
    tam = grupos.size().to_numpy()
    largo = int(tam.max())
    filas = np.full((len(tam), largo), -1, dtype=np.int64)
    y = np.zeros((len(tam), largo), dtype=np.float32)
    fila_item = df["item_key"].map(cat_.fila).to_numpy()
    inicio = np.concatenate([[0], np.cumsum(tam)[:-1]])
    for k, (a, n) in enumerate(zip(inicio, tam)):
        filas[k, :n] = fila_item[a:a + n]
        y[k, :n] = df["y"].to_numpy()[a:a + n]
    return {"filas": torch.from_numpy(filas), "y": torch.from_numpy(y), "hist": hist, "perfil": perfil}, media, desv


def perdida(modelo, cat_, b):
    u = vectores_proveedor(modelo, cat_, b["hist"], b["perfil"])
    e = codificar_items(modelo, cat_, b["filas"])
    s = modelo.escala * (e @ u.unsqueeze(-1)).squeeze(-1)
    s = s.masked_fill(b["filas"] < 0, -1e9)
    logp = torch.log_softmax(s, dim=1)
    return -((logp * b["y"]).sum(dim=1) / b["y"].sum(dim=1).clamp(min=1)).mean()


def lotes(datos, tam, rng=None):
    n = datos["filas"].shape[0]
    orden = rng.permutation(n) if rng is not None else np.arange(n)
    for k in range(0, n, tam):
        idx = torch.from_numpy(orden[k:k + tam])
        yield {c: v[idx] for c, v in datos.items()}


def entrenar(corte, params, cat_, base):
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    entren, valid = mo.datos_entrenamiento(corte, base, PERFIL, llaves=("actor_id", "item_key"))
    tr, media, desv = preparar(entren, cat_)
    va, _, _ = preparar(valid, cat_, media, desv)
    modelo = DosTorres(cat_.tamanos, len(PERFIL), params["dim"], params["dropout"])
    opt = torch.optim.Adam(modelo.parameters(), lr=LR)
    mejor, estado, sin_mejora, historia = float("inf"), None, 0, []
    for epoca in range(EPOCAS):
        modelo.train()
        for b in lotes(tr, LOTE, rng):
            opt.zero_grad()
            l = perdida(modelo, cat_, b)
            l.backward()
            opt.step()
        modelo.eval()
        with torch.no_grad():
            lv = float(np.mean([perdida(modelo, cat_, b).item() for b in lotes(va, 512)]))
        historia.append(round(lv, 4))
        if lv < mejor - 1e-4:
            mejor, estado, sin_mejora = lv, {k: v.clone() for k, v in modelo.state_dict().items()}, 0
        else:
            sin_mejora += 1
            if sin_mejora >= PACIENCIA:
                break
    modelo.load_state_dict(estado)
    modelo.eval()
    return modelo, (media, desv), {"consultas": int(tr["filas"].shape[0]), "perdida_validacion": historia}


def puntaje(modelo, norm, cat_, df):
    nc = int(df["ci"].max()) + 1
    primeras = df.iloc[::nc]
    perfil = primeras[PERFIL].astype(np.float32).fillna(0).to_numpy()
    perfil = torch.from_numpy((perfil - norm[0]) / norm[1])
    hist = cat_.historial_de(primeras["actor_id"].to_numpy(), pd.to_datetime(primeras["lunes"]).to_numpy())
    filas = torch.from_numpy(df["item_key"].iloc[:nc].map(cat_.fila).to_numpy(np.int64))
    with torch.no_grad():
        u = vectores_proveedor(modelo, cat_, hist, perfil)
        e = codificar_items(modelo, cat_, filas)
        return (u @ e.T).numpy().ravel()


def main():
    t0 = time.time()
    torch.set_num_threads(8)
    base = ft.carpeta_features()
    print("1. catalogo e historiales")
    cat_ = Catalogo()
    print("2. grilla en V")
    grilla = []
    for params in GRILLA:
        modelo, norm, info = entrenar("V", params, cat_, base)
        n = [ev.metricas_lunes(df, puntaje(modelo, norm, cat_, df))[0]["ndcg@10"].to_numpy()
             for df in (ex.leer_lunes(t) for t in protocolo.lunes_de_corte("V"))]
        grilla.append({"params": params, "ndcg@10_V": float(np.concatenate(n).mean()), **info})
        print(f"   {params}: ndcg@10={grilla[-1]['ndcg@10_V']:.4f}", flush=True)
    mejor = max(range(len(grilla)), key=lambda k: (grilla[k]["ndcg@10_V"], -k))
    params = GRILLA[mejor]
    print("3. un modelo por corte")
    modelos, infos = {}, {}
    for corte in ex.TODOS:
        m, norm, infos[corte] = entrenar(corte, params, cat_, base)
        modelos[corte] = (m, norm)
        torch.save(m.state_dict(), os.path.join(ex.carpeta("m3"), f"modelo_{corte}.pt"))
        print(f"   {corte}: {infos[corte]}", flush=True)
    por, conc = ex.evaluar({"M3": lambda c, df: puntaje(*modelos[c], cat_, df)}, ex.TODOS)
    resumen = {"params": params, "grilla": grilla, "entrenamiento": infos,
               "modelos": {"M3": ev.resumen_modelo(por)}, "concentracion": conc, "criterio": criterio_m3(por)}
    ex.guardar("m3", por, resumen)
    ex.registro("m3", {"params": params, "torch": torch.__version__, "entrenamiento": infos}, t0)
    ex.imprimir(resumen["modelos"])
    print(json.dumps(resumen["criterio"]["decision"], ensure_ascii=False, indent=1))


def criterio_m3(por_m3):
    m2 = ex.leer_por_consulta("m2", "M2")
    comp = ev.comparar(por_m3, m2)
    cortes = [c for c in protocolo.PRUEBA if comp[c]["relativa"] is not None and comp[c]["relativa"] >= 0.05]
    seg = ex.relativa_por_segmento(por_m3, m2)
    frios = seg.get("con_historial=False", {}).get("relativa")
    decision = {"cortes_con_5pct_o_mas": cortes, "condicion_cortes": len(cortes) >= 3,
                "ic95_prueba": comp["prueba"]["ic95"], "condicion_ic": comp["prueba"]["ic95"][0] > 0,
                "relativa_sin_historial": frios, "condicion_sin_historial": frios is not None and frios >= -0.05}
    decision["adopta_M3"] = all(decision[k] for k in ["condicion_cortes", "condicion_ic", "condicion_sin_historial"])
    return {"comparacion": comp, "segmentos": seg, "decision": decision}
