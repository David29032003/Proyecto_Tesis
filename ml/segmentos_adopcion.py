# Segunda condicion de adopcion de M2 (dictamen B3): ningun segmento cae mas de 5 % respecto de M1.
#
# A diferencia del contraste del umbral de H1 (ml/reproducir_cuadro7.py), que es una afirmacion global, la adopcion
# de M2 exige ademas que el modelo no empeore de forma apreciable en ningun segmento. Aqui se mide, por segmento
# as-of (actividad economica, region declarada, condicion MYPE), el cambio relativo de NDCG@10 de M2 frente a M1 con
# su intervalo de confianza (bootstrap pareado por proveedor, 1 000 remuestras, semilla 0) sobre C1-C4.
#
# Fuentes (ya reproducen el Cuadro 7): data/experimentos/{m2,baselines}/por_consulta.parquet. Los segmentos vienen
# as-of en esas tablas (ev.segmentos). El actor se seudonimiza con HMAC-SHA-256 (clave secreta local, dictamen G4).
#
# Salidas:
#   docs/correccion/metricas_por_consulta_segmentos.csv  una fila por consulta con columnas de segmento, sin
#                                                         identificadores directos (clave HMAC).
#   docs/correccion/adopcion_segmentos.md                cuadro de segmentos con IC y veredicto de la 2a condicion.
#
# Uso:  python ml/segmentos_adopcion.py   /   make adopcion-segmentos

import os
import sys

import duckdb
import numpy as np
import pandas as pd

import evaluacion as ev

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
from medicion_fuga import clave_hmac, seudo  # misma clave secreta local, no publicada  # noqa: E402

EXP = os.path.join(RAIZ, "data", "experimentos")
PLATA = os.path.join(RAIZ, "data", "silver", "plata.duckdb")
CSV = os.path.join(RAIZ, "docs", "correccion", "metricas_por_consulta_segmentos.csv")
MD = os.path.join(RAIZ, "docs", "correccion", "adopcion_segmentos.md")
CORTES = ["C1", "C2", "C3", "C4"]
SEGMENTOS = ["actividad", "region", "mype_estado"]
UMBRAL_CAIDA = -0.05   # la adopcion exige que ningun segmento caiga mas de 5 %
B, SEMILLA = 1000, 0


def cargar():
    m2 = pd.read_parquet(os.path.join(EXP, "m2", "por_consulta.parquet"))
    m2 = m2[m2["modelo"] == "M2"]
    m1 = pd.read_parquet(os.path.join(EXP, "baselines", "por_consulta.parquet"))
    m1 = m1[m1["modelo"] == "M1"]
    llave = ["corte", "lunes", "actor_id"]
    j = m2.merge(m1[llave + ["ndcg@10"]], on=llave, suffixes=("_m2", "_m1"))
    j = j[j["corte"].isin(CORTES)].reset_index(drop=True)
    # seudonimo del actor por HMAC del RUC (dictamen G4); nunca se publica el actor_id ni el RUC
    con = duckdb.connect()
    con.execute(f"attach '{PLATA.replace(chr(92), '/')}' as p (read_only)")
    ruc = con.execute("select actor_id, ruc from p.actores").df().set_index("actor_id")["ruc"].to_dict()
    con.close()
    clave = clave_hmac()
    j["id_protegido"] = j["actor_id"].map(lambda a: seudo(clave, str(ruc.get(a, a))))
    return j


def ic_relativa(d):
    # IC del cambio relativo M2/M1 - 1, remuestreando proveedores completos (id_protegido) con todas sus consultas
    g = d["id_protegido"].to_numpy()
    m2, m1 = d["ndcg@10_m2"].to_numpy(float), d["ndcg@10_m1"].to_numpy(float)
    idx = pd.Series(range(len(d)))
    grupos = idx.groupby(g).apply(lambda s: s.to_numpy()).to_dict()
    claves = list(grupos.keys())
    rng = np.random.default_rng(SEMILLA)
    rel = []
    for _ in range(B):
        elegidos = rng.choice(len(claves), len(claves), replace=True)
        filas = np.concatenate([grupos[claves[e]] for e in elegidos])
        b1 = m1[filas].mean()
        rel.append(m2[filas].mean() / b1 - 1 if b1 else np.nan)
    rel = np.asarray(rel, float)
    return [float(np.nanquantile(rel, 0.025)), float(np.nanquantile(rel, 0.975))]


def tabla(j):
    filas = []
    for seg in SEGMENTOS:
        for valor, d in j.groupby(seg):
            m2m, m1m = d["ndcg@10_m2"].mean(), d["ndcg@10_m1"].mean()
            rel = m2m / m1m - 1 if m1m else np.nan
            lo, hi = ic_relativa(d)
            filas.append({"dimension": seg, "segmento": str(valor), "consultas": len(d),
                          "proveedores": d["id_protegido"].nunique(), "M2": m2m, "M1": m1m,
                          "relativa": rel, "ic_lo": lo, "ic_hi": hi,
                          "cae_mas_5pct": bool(lo < UMBRAL_CAIDA)})
    return pd.DataFrame(filas)


def main():
    j = cargar()
    cols = ["id_protegido", "corte", "lunes", "con_historial", "actividad", "region", "mype_estado",
            "ndcg@10_m2", "ndcg@10_m1"]
    j[cols].to_csv(CSV, index=False)

    t = tabla(j)
    cae = t[t["cae_mas_5pct"]]
    lineas = [
        "# Segunda condicion de adopcion de M2: ningun segmento cae mas de 5 % (dictamen B3)",
        "",
        "Cambio relativo de NDCG@10 de M2 frente a M1 por segmento *as-of*, con IC95 pareado por proveedor "
        f"(bootstrap, B = {B}, semilla {SEMILLA}) sobre C1-C4. Fuente: `data/experimentos/{{m2,baselines}}/"
        "por_consulta.parquet` (reproduce el Cuadro 7). Seudonimizacion del actor por HMAC-SHA-256.",
        "",
        "| Dimension | Segmento | Consultas | Prov. | M2 | M1 | Rel. | IC95 rel. | ¿Cae >5 %? |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in t.iterrows():
        lineas.append(f"| {r['dimension']} | {r['segmento']} | {r['consultas']} | {r['proveedores']} | "
                      f"{r['M2']:.4f} | {r['M1']:.4f} | {r['relativa']*100:+.2f} % | "
                      f"[{r['ic_lo']*100:+.2f} %; {r['ic_hi']*100:+.2f} %] | {'SI' if r['cae_mas_5pct'] else 'no'} |")
    lineas += [
        "",
        f"**Veredicto de la 2a condicion de adopcion:** " +
        ("ningun segmento cae mas de 5 % (el limite inferior del IC relativo queda por encima de -5 % en todos), "
         "**se cumple**." if cae.empty else
         f"**NO se cumple**: caen mas de 5 % {', '.join(cae['dimension']+'='+cae['segmento'])}."),
        "",
        "La regla usa el **limite inferior** del IC del cambio relativo: un segmento 'cae mas de 5 %' solo si, aun "
        "en el peor caso del remuestreo, M2 queda mas de 5 % por debajo de M1. Combinada con el contraste del umbral "
        "de H1 (`cuadro7_reconstruido.md`), completa la decision de adoptar M2.",
        "",
        f"Archivo por consulta con segmentos (sin identificadores directos): "
        f"`{os.path.relpath(CSV, RAIZ).replace(os.sep, '/')}` ({len(j)} consultas).",
    ]
    md = "\n".join(lineas)
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
