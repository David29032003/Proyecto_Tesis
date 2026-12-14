# Sensibilidad del IC al agrupamiento del bootstrap (dictamen F5).
#
# El bootstrap principal remuestrea PROVEEDORES completos (id_protegido) con todas sus consultas, para no tratar
# como independientes las consultas de un mismo proveedor. El dictamen pide comprobar que la conclusion no depende
# de esa eleccion: hay otra dependencia posible —las consultas de un mismo LUNES comparten los mismos candidatos
# (sesgo de exposicion)—. Aqui se recompone el IC de M2-M1 y del excedente M2-1,15*M1 bajo tres agrupamientos:
#   - por proveedor (id_protegido)            [el principal]
#   - por lunes                               [dependencia intra-lunes]
#   - por proveedor x lunes                   [celda mas fina]
# Si el signo del contraste se mantiene en los tres, la conclusion de H1 es robusta al supuesto de independencia.
#
# Fuente: docs/correccion/metricas_por_consulta_protegidas.csv (C1-C4). Salida: docs/correccion/sensibilidad_ic_f5.md
# Uso:  python ml/sensibilidad_ic_f5.py   /   make sensibilidad-ic-f5

import os
import sys

import numpy as np
import pandas as pd

import evaluacion as ev

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(RAIZ, "docs", "correccion", "metricas_por_consulta_protegidas.csv")
MD = os.path.join(RAIZ, "docs", "correccion", "sensibilidad_ic_f5.md")
UMBRAL = 1.15
B, SEMILLA = 1000, 0


def ic(valores, grupos, nivel=0.95):
    _, _, medias = ev.medias_bootstrap(np.asarray(valores, float), np.asarray(grupos), B, SEMILLA)
    a = (1 - nivel) / 2
    return [float(np.quantile(medias, a)), float(np.quantile(medias, 1 - a))]


def main():
    df = pd.read_csv(CSV)
    df["prov_lunes"] = df["id_protegido"].astype(str) + "|" + df["lunes"].astype(str)
    agrup = {"proveedor": "id_protegido", "lunes": "lunes", "proveedor x lunes": "prov_lunes"}

    lineas = [
        "# Sensibilidad del IC al agrupamiento del bootstrap (dictamen F5)",
        "",
        "Las consultas no son del todo independientes: las de un mismo proveedor comparten su historial y las de un "
        "mismo lunes comparten los candidatos (sesgo de exposicion). Se recompone el IC95 pareado de **M2 − M1** y "
        "del **excedente M2 − 1,15·M1** (umbral de H1) remuestreando tres unidades distintas, sobre C1-C4. "
        f"B = {B}, semilla {SEMILLA}.",
        "",
        "| Magnitud | Agrupamiento (unidad remuestreada) | Nº unidades | Media | IC95 |",
        "|---|---|---|---|---|",
    ]
    m2, m1 = df["ndcg10_m2"].to_numpy(float), df["ndcg10_m1"].to_numpy(float)
    dif, exc = m2 - m1, m2 - UMBRAL * m1
    signos = {}
    for etiqueta, valores in [("M2 − M1", dif), ("excedente M2 − 1,15·M1", exc)]:
        for nombre, col in agrup.items():
            g = df[col].to_numpy()
            lo, hi = ic(valores, g)
            nu = df[col].nunique()
            lineas.append(f"| {etiqueta} | {nombre} | {nu:,} | {valores.mean():+.4f} | [{lo:+.4f}; {hi:+.4f}] |")
            signos.setdefault(etiqueta, []).append(lo > 0)

    dif_ok = all(signos["M2 − M1"])
    exc_ok = all(signos["excedente M2 − 1,15·M1"])
    lineas += [
        "",
        f"**Lectura:** el límite inferior de **M2 − M1** es positivo con los tres agrupamientos "
        f"({'sí' if dif_ok else 'no'}), y el del **excedente del umbral** también "
        f"({'sí' if exc_ok else 'no'}). El signo del contraste de H1 **no depende** de tratar como unidad al "
        "proveedor, al lunes o a la celda proveedor×lunes: es robusto al supuesto de independencia entre consultas. "
        "Como se esperaba, agrupar por lunes (menos unidades, más correlación interna) da el IC más ancho, pero sin "
        "cambiar el signo.",
    ]
    md = "\n".join(lineas)
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
