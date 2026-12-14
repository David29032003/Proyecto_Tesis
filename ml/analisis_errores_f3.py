# Analisis de errores reproducible (dictamen F3): Cuadro 15 con 12 casos trazables + histograma de Delta.
#
# Regla determinista (sin eleccion manual): por cada grupo —mejora (Delta>0), empate (Delta=0), empeora (Delta<0)
# del NDCG@10 entre M2 y M1— se toman los 4 casos de mayor |Delta|, con desempate por el identificador protegido.
# Son 12 casos. Por caso: corte, lunes, id protegido, historial, nº de candidatos, posicion de la oferta observada
# bajo M1 y bajo M2, y las 5 caracteristicas de mayor contribucion (SHAP) de M2 en la oferta observada. Se publica
# ademas el top-10 de M1 y de M2 por caso (items seudonimizados) y el histograma de Delta por consulta.
#
# Identificadores: actor e item se seudonimizan con HMAC-SHA-256 (clave secreta local, dictamen G4). No se publica
# ningun RUC ni codigo de item.
#
# Salidas:
#   docs/correccion/analisis_errores_f3.md    Cuadro 15 + histograma
#   docs/correccion/casos_trazables_f3.csv    top-10 de M1 y M2 por caso (items seudonimizados)
# Uso:  python ml/analisis_errores_f3.py   /   make analisis-errores-f3

import json
import os
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

import evaluacion as ev
import experimento as ex
import features as ft
import modelos as mo
import protocolo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
from medicion_fuga import clave_hmac, seudo  # noqa: E402

PLATA = os.path.join(RAIZ, "data", "silver", "plata.duckdb")
MD = os.path.join(RAIZ, "docs", "correccion", "analisis_errores_f3.md")
CSV = os.path.join(RAIZ, "docs", "correccion", "casos_trazables_f3.csv")
CORTES = protocolo.PRUEBA
POR_GRUPO = 4


def pesos_m1():
    return json.load(open(os.path.join(RAIZ, "data", "experimentos", "baselines", "resumen.json"),
                          encoding="utf-8"))["pesos_m1"]


def mapa_ruc():
    import duckdb
    con = duckdb.connect()
    con.execute(f"attach '{PLATA.replace(chr(92), '/')}' as p (read_only)")
    m = con.execute("select actor_id, ruc from p.actores").df().set_index("actor_id")["ruc"].to_dict()
    con.close()
    return m


def posicion_observada(orden_desc, label):
    # posicion (1-indexada) del mejor positivo bajo un orden descendente de puntajes
    pos = np.argsort(-orden_desc, kind="stable")
    rangos = np.empty(len(orden_desc), int)
    rangos[pos] = np.arange(1, len(orden_desc) + 1)
    positivos = np.where(label == 1)[0]
    return int(rangos[positivos].min()) if len(positivos) else None, pos


def elegir_casos(j):
    j = j.assign(delta=j["m2"] - j["m1"], abs_delta=(j["m2"] - j["m1"]).abs())
    grupos = {"mejora": j[j["delta"] > 0], "empate": j[j["delta"] == 0], "empeora": j[j["delta"] < 0]}
    casos = []
    for nombre, d in grupos.items():
        d = d.sort_values(["abs_delta", "id_protegido"], ascending=[False, True]).head(POR_GRUPO)
        for _, r in d.iterrows():
            casos.append({**r.to_dict(), "grupo": nombre})
    return casos, {k: len(v) for k, v in grupos.items()}


def histograma(delta):
    bordes = [-1.01, -0.5, -0.25, -0.05, -1e-9, 1e-9, 0.05, 0.25, 0.5, 1.01]
    etiquetas = ["[-1,-0.5)", "[-0.5,-0.25)", "[-0.25,-0.05)", "[-0.05,0)", "=0",
                 "(0,0.05]", "(0.05,0.25]", "(0.25,0.5]", "(0.5,1]"]
    cont, _ = np.histogram(delta, bins=bordes)
    return list(zip(etiquetas, cont.tolist()))


def main():
    os.chdir(RAIZ)   # las vistas de plata.duckdb referencian parquet con ruta relativa a la raiz del repo
    clave = clave_hmac()
    ruc = mapa_ruc()
    w = pesos_m1()
    m2p = ex.leer_por_consulta("m2", "M2")
    m1p = ex.leer_por_consulta("baselines", "M1")
    llave = ["corte", "lunes", "actor_id"]
    j = (m2p[llave + ["ndcg@10", "con_historial", "n_pos"]].rename(columns={"ndcg@10": "m2"})
         .merge(m1p[llave + ["ndcg@10"]].rename(columns={"ndcg@10": "m1"}), on=llave))
    j = j[j["corte"].isin(CORTES)].reset_index(drop=True)
    j["id_protegido"] = j["actor_id"].map(lambda a: seudo(clave, str(ruc.get(a, a))))

    casos, tam = elegir_casos(j)
    booster = {c: lgb.Booster(model_file=os.path.join(RAIZ, "data", "experimentos", "m2", f"modelo_{c}.txt"))
               for c in CORTES}

    filas_cuadro, filas_csv = [], []
    cache = {}
    for caso in casos:
        c, t, actor = caso["corte"], pd.Timestamp(caso["lunes"]), caso["actor_id"]
        if (c, t) not in cache:
            df = ex.leer_lunes(t.date() if hasattr(t, "date") else t)
            df = df.assign(_s2=mo.puntaje_m2(booster[c], df), _s1=mo.m1(df, w))
            cache[(c, t)] = df
        df = cache[(c, t)]
        d = df[df["actor_id"] == actor]
        s1, s2, label = d["_s1"].to_numpy(), d["_s2"].to_numpy(), d["label"].to_numpy()
        items = d["item_key"].to_numpy()
        n_cand = len(d)
        p1, _ = posicion_observada(s1, label)
        p2, orden2 = posicion_observada(s2, label)
        idp = seudo(clave, str(ruc.get(actor, actor)))

        # SHAP de M2 en la oferta observada (el positivo mejor rankeado por M2)
        feats = d[ft.FEATURES]
        contrib = booster[c].predict(feats, pred_contrib=True)  # (n, n_feat+1)
        positivos = np.where(label == 1)[0]
        if len(positivos):
            # el positivo con mejor (menor) posicion M2
            rangos = np.empty(len(s2), int); rangos[np.argsort(-s2, kind="stable")] = np.arange(1, len(s2) + 1)
            fila_obs = positivos[np.argmin(rangos[positivos])]
        else:
            fila_obs = int(np.argmax(s2))
        aportes = contrib[fila_obs, :-1]
        top5 = np.argsort(-np.abs(aportes))[:5]
        shap5 = "; ".join(f"{ft.FEATURES[k]} ({aportes[k]:+.2f})" for k in top5)

        filas_cuadro.append({
            "grupo": caso["grupo"], "corte": c, "lunes": str(t.date()), "id_protegido": idp,
            "con_historial": bool(caso["con_historial"]), "n_cand": n_cand, "n_pos": int(caso["n_pos"]),
            "pos_obs_M1": p1, "pos_obs_M2": p2, "delta_ndcg": round(float(caso["delta"]), 4), "shap_M2": shap5})
        # top-10 de cada modelo (items seudonimizados), para el CSV trazable
        for modelo, s in [("M1", s1), ("M2", s2)]:
            top = np.argsort(-s, kind="stable")[:10]
            for rango, k in enumerate(top, 1):
                filas_csv.append({"id_protegido": idp, "corte": c, "lunes": str(t.date()), "modelo": modelo,
                                  "rango": rango, "item_seudonimo": seudo(clave, str(items[k])),
                                  "es_oferta_observada": bool(label[k] == 1)})

    pd.DataFrame(filas_csv).to_csv(CSV, index=False)

    hist = histograma(j["m2"].to_numpy() - j["m1"].to_numpy())
    lineas = [
        "# Cuadro 15: analisis de errores reproducible (dictamen F3)",
        "",
        f"Regla determinista: por grupo (mejora / empate / empeora segun Delta = NDCG@10 de M2 - M1) los "
        f"{POR_GRUPO} casos de mayor |Delta|, desempate por identificador protegido. Actor e item seudonimizados "
        f"por HMAC-SHA-256. Universo: {len(j)} consultas de C1-C4 "
        f"(mejora {tam['mejora']}, empate {tam['empate']}, empeora {tam['empeora']}).",
        "",
        "| Grupo | Corte | Lunes | Id prot. | Hist. | Cand. | Posit. | Pos.obs M1 | Pos.obs M2 | Δndcg | 5 caract. de mayor contribucion (SHAP) de M2 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in filas_cuadro:
        lineas.append(f"| {f['grupo']} | {f['corte']} | {f['lunes']} | {f['id_protegido']} | "
                      f"{'si' if f['con_historial'] else 'no'} | {f['n_cand']} | {f['n_pos']} | "
                      f"{f['pos_obs_M1']} | {f['pos_obs_M2']} | {f['delta_ndcg']:+.4f} | {f['shap_M2']} |")
    lineas += ["", "## Histograma de Δ (NDCG@10 de M2 − M1) por consulta, C1-C4", "",
               "| Rango de Δ | Consultas |", "|---|---|"]
    for et, n in hist:
        lineas.append(f"| {et} | {n} |")
    lineas += ["",
               f"Detalle trazable (top-10 de M1 y M2 por caso, items seudonimizados): "
               f"`{os.path.relpath(CSV, RAIZ).replace(os.sep, '/')}`.",
               "",
               "Lectura: la masa de consultas esta en `=0` (sin positivo recuperable en el top por ninguno de los "
               "dos) y en mejoras pequenas (0, 0.05]; las mejoras y caidas grandes son pocas y trazables caso a "
               "caso con la columna SHAP, que muestra en que caracteristica se apoyo M2 en cada oferta observada."]
    md = "\n".join(lineas)
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
