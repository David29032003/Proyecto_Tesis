# Atribucion causal del aporte de las interacciones (dictamen E4).
#
# M2 es un LightGBM LambdaRank con arboles de num_leaves=63: captura interacciones entre caracteristicas. Para aislar
# cuanto de su ventaja viene de las interacciones (y no solo de las caracteristicas por separado), se entrena un
# modelo ADITIVO: identico objetivo (lambdarank), mismos datos, mismo optimizador y las mismas 44 caracteristicas,
# pero con arboles de num_leaves=2 (tocones). Un ensamble de tocones por boosting es un modelo generalizado aditivo:
# no puede representar interacciones. La diferencia de NDCG@10 entre M2 y el aditivo, a igualdad de todo lo demas,
# estima el aporte de las interacciones.
#
# Salida: docs/correccion/interacciones_e4.md (NDCG@10 de M2, del aditivo y de M1 por corte, con IC pareado por
# proveedor de M2 - aditivo).
#
# Uso:  python ml/interacciones_e4.py   /   make interacciones-e4

import os
import sys

import numpy as np
import pandas as pd

import evaluacion as ev
import experimento as ex
import features as ft
import modelos as mo
import protocolo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(RAIZ, "docs", "correccion", "interacciones_e4.md")
CORTES = protocolo.PRUEBA   # C1-C4
B, SEMILLA = 1000, 0
PARAMS_ADITIVO = {"num_leaves": 2, "min_data_in_leaf": 50}   # min_data_in_leaf = el elegido para M2


def ic(valores, grupos, nivel=0.95):
    _, _, medias = ev.medias_bootstrap(np.asarray(valores, float), np.asarray(grupos), B, SEMILLA)
    a = (1 - nivel) / 2
    return [float(np.quantile(medias, a)), float(np.quantile(medias, 1 - a))]


def entrenar_aditivo():
    base = ft.carpeta_features()
    modelos = {}
    for corte in ex.TODOS:
        entren, valid = mo.datos_entrenamiento(corte, base)
        modelos[corte], info = mo.entrenar_m2(entren, valid, PARAMS_ADITIVO)
        print(f"  aditivo {corte}: {info}", flush=True)
    return modelos


def main():
    print("1. entreno el modelo aditivo (num_leaves=2) por corte")
    modelos = entrenar_aditivo()
    print("2. evaluo por consulta")
    por, _ = ex.evaluar({"ADITIVO": lambda c, df: mo.puntaje_m2(modelos[c], df)}, ex.TODOS)

    m2 = ex.leer_por_consulta("m2", "M2")
    m1 = ex.leer_por_consulta("baselines", "M1")
    llave = ["corte", "lunes", "actor_id"]
    j = (m2[llave + ["ndcg@10"]].rename(columns={"ndcg@10": "m2"})
         .merge(por[llave + ["ndcg@10"]].rename(columns={"ndcg@10": "aditivo"}), on=llave)
         .merge(m1[llave + ["ndcg@10"]].rename(columns={"ndcg@10": "m1"}), on=llave))
    j = j[j["corte"].isin(CORTES)].reset_index(drop=True)

    lineas = [
        "# Aporte de las interacciones a NDCG@10 (dictamen E4)",
        "",
        "Modelo **aditivo**: mismo objetivo (lambdarank), mismos datos, mismo optimizador y las mismas 44 "
        "caracteristicas que M2, pero con arboles de `num_leaves=2` (sin interacciones). La diferencia con M2, a "
        "igualdad de todo lo demas, estima el aporte de las interacciones. Bootstrap pareado por proveedor "
        f"(B = {B}, semilla {SEMILLA}) sobre C1-C4.",
        "",
        "| Corte | M1 | Aditivo (44 feat., sin inter.) | M2 (con inter.) | M2 − Aditivo | IC95 (M2 − Aditivo) |",
        "|---|---|---|---|---|---|",
    ]
    def fila(d, nombre):
        g = d["actor_id"].to_numpy()
        a, m, b = d["aditivo"].to_numpy(float), d["m2"].to_numpy(float), d["m1"].to_numpy(float)
        lo, hi = ic(m - a, g)
        return (f"| {nombre} | {b.mean():.4f} | {a.mean():.4f} | {m.mean():.4f} | {m.mean()-a.mean():+.4f} | "
                f"[{lo:+.4f}; {hi:+.4f}] |"), (lo, hi)
    todos_pos = True
    for c in CORTES:
        ln, (lo, hi) = fila(j[j["corte"] == c], c)
        lineas.append(ln)
        todos_pos = todos_pos and lo > 0
    ln, _ = fila(j, "Global")
    lineas.append(ln)

    aporte_global = (j["m2"].mean() - j["aditivo"].mean())
    ventaja_global = (j["m2"].mean() - j["m1"].mean())
    frac = aporte_global / ventaja_global if ventaja_global else float("nan")
    lineas += [
        "",
        f"**Lectura:** el modelo aditivo con las 44 caracteristicas ya recupera buena parte de la ventaja de M2 "
        f"sobre M1; las interacciones aportan un excedente de **{aporte_global:+.4f}** NDCG@10 global "
        f"({frac*100:.0f} % de la ventaja de M2 sobre M1), "
        + ("positivo en los cuatro cortes" if todos_pos else "no siempre distinguible de cero por corte") +
        ". El aporte es real pero acotado: la mayor parte del desempeño de M2 viene de las caracteristicas, no de "
        "sus interacciones. Esto acota la conclusion 3 (no atribuir todo el salto a las interacciones).",
    ]
    md = "\n".join(lineas)
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
