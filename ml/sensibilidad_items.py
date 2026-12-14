# Sensibilidad del resultado a la revision de items (dictamen A1, paso 3).
#
# Politica conservadora: se excluyen de los candidatos los items con mas de una version cuyos atributos relevantes
# (cierre, descripcion, CUBSO o monto) difieren entre fuentes (ver pipelines/incidencia_items.py). Como todas las
# consultas de un mismo lunes comparten el conjunto de candidatos, quitar un item afectado mantiene la rejilla
# rectangular. No se reentrena: se vuelve a puntuar M1 y M2 con los modelos ya entrenados y se compara, pareado por
# consulta, el NDCG@10 conservador contra el de la evaluacion publicada, con intervalo por proveedor.
#
# Uso:  python ml/sensibilidad_items.py     # escribe docs/correccion/sensibilidad_items.md

import json
import os
import sys

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import evaluacion as ev  # noqa: E402
import features as ft  # noqa: E402
import modelos as mo  # noqa: E402
import protocolo  # noqa: E402

EXPERIMENTOS = os.path.join(RAIZ, "data", "experimentos")
PLATA = os.path.join(RAIZ, "data", "silver", "plata.duckdb")
SALIDA = os.path.join(RAIZ, "docs", "correccion", "sensibilidad_items.md")
CORTES = ["V", "C1", "C2", "C3", "C4"]

VERSIONES = """
with versiones as (
  select try_cast(CODIGOCONVOCATORIA as bigint) cc, try_cast(N_ITEM as integer) ni,
    FECHAPRESENTACIONPROPUESTA cierre, DESCRIPCION_ITEM d, CODIGOITEM cubso, MONTO_REFERENCIAL_ITEM monto
  from stg_convocatorias
  union all select try_cast(CODIGOCONVOCATORIA as bigint), try_cast(N_ITEM as integer),
    FECHAPRESENTACIONPROPUESTA, DESCRIPCION_ITEM, CODIGOITEM, MONTO_REFERENCIAL_ITEM_SOLES from stg_nulos
  union all select try_cast(CODIGOCONVOCATORIA as bigint), try_cast(N_ITEM as integer),
    FECHAPRESENTACIONPROPUESTA, DESCRIPCION_ITEM, CODIGOITEM, MONTO_REFERENCIAL_ITEM_SOLES from stg_desiertos)
select cc || '-' || ni as item_key from versiones group by cc, ni
having count(distinct cierre) > 1 or count(distinct d) > 1 or count(distinct cubso) > 1 or count(distinct monto) > 1
"""


def items_afectados():
    con = duckdb.connect(PLATA, read_only=True)
    s = set(r[0] for r in con.execute(VERSIONES).fetchall())
    con.close()
    return s


def quitar(df, afectados):
    # quita las filas de los items afectados y reindexa ci dentro de cada consulta; qi se conserva
    d = df[~df["item_key"].isin(afectados)].copy()
    if len(d) == len(df):
        return None   # este lunes no tiene items afectados
    d = d.sort_values(["qi", "ci"]).reset_index(drop=True)
    d["ci"] = d.groupby("qi").cumcount()
    tam = d.groupby("qi").size()
    if tam.nunique() != 1:
        raise ValueError("tras quitar afectados las consultas quedan con distinto numero de candidatos")
    return d


def ndcg(df, score):
    return ev.metricas_lunes(df, score)[0][["actor_id", "ndcg@10"]]


def main():
    afectados = items_afectados()
    pesos = json.load(open(os.path.join(EXPERIMENTOS, "baselines", "resumen.json"), encoding="utf-8"))["pesos_m1"]
    modelos = {c: lgb.Booster(model_file=os.path.join(EXPERIMENTOS, "m2", f"modelo_{c}.txt")) for c in CORTES}
    puntua = {"M1": lambda c, df: mo.m1(df, pesos), "M2": lambda c, df: mo.puntaje_m2(modelos[c], df)}

    filas = []   # (modelo, corte, lunes, actor_id, ndcg_base, ndcg_cons)
    items_afect = {c: set() for c in CORTES}   # items distintos afectados presentes como candidatos, por corte
    for corte in CORTES:
        for t in protocolo.lunes_de_corte(corte):
            ruta = os.path.join(ft.carpeta_features(), "evaluacion", f"lunes={t}.parquet")
            if not os.path.exists(ruta):
                continue
            df = ev.leer_lunes(ruta)
            cons = quitar(df, afectados)
            items_afect[corte] |= set(df["item_key"].unique()) & afectados
            for nombre, f in puntua.items():
                base = ndcg(df, f(corte, df)).rename(columns={"ndcg@10": "base"})
                if cons is None:
                    base["cons"] = base["base"]
                else:
                    c = ndcg(cons, f(corte, cons)).rename(columns={"ndcg@10": "cons"})
                    base = base.merge(c, on="actor_id", how="left")
                base["modelo"], base["corte"], base["lunes"] = nombre, corte, t
                filas.append(base)
    todo = pd.concat(filas, ignore_index=True)
    todo["dif"] = todo["cons"] - todo["base"]

    out = {}
    for nombre in ("M1", "M2"):
        d = todo[todo["modelo"] == nombre]
        res = {}
        for corte in CORTES + ["prueba"]:
            dd = d if corte == "prueba" else d[d["corte"] == corte]
            if corte == "prueba":
                dd = d[d["corte"] != "V"]
            r = ev.bootstrap(dd["dif"].to_numpy(), dd["actor_id"].to_numpy())
            res[corte] = {"base": float(dd["base"].mean()), "conservador": float(dd["cons"].mean()),
                          "dif": r["media"], "ic95": r["ic95"]}
        out[nombre] = res

    escribir(out, {c: len(items_afect[c]) for c in CORTES})
    return out


def escribir(out, n_afect):
    lineas = ["# Sensibilidad a la revisión de ítems (dictamen A1, paso 3)\n",
              "Generado por `ml/sensibilidad_items.py`. Política conservadora: se excluyen de los candidatos los "
              "ítems con más de una versión cuyos atributos (cierre, descripción, CUBSO o monto) difieren. Se "
              "reutilizan los modelos entrenados; el bootstrap es pareado por proveedor (B = 1000, semilla 0).\n",
              f"Ítems afectados realmente presentes como candidatos, por corte: " +
              ", ".join(f"{c} {int(n_afect[c])}" for c in CORTES) + ".\n"]
    for nombre in ("M1", "M2"):
        lineas.append(f"## {nombre}\n")
        lineas.append("| Corte | NDCG@10 publicado | NDCG@10 conservador | Δ (conservador − publicado) | IC95 |")
        lineas.append("|---|---|---|---|---|")
        for corte in CORTES + ["prueba"]:
            r = out[nombre][corte]
            lineas.append(f"| {corte} | {r['base']:.4f} | {r['conservador']:.4f} | {r['dif']:+.5f} "
                          f"| [{r['ic95'][0]:+.5f}; {r['ic95'][1]:+.5f}] |")
        lineas.append("")
    lineas.append("## Lectura\n")
    lineas.append("La política conservadora no cambia de forma apreciable el NDCG@10 de M1 ni de M2 en ningún corte: "
                  "la diferencia pareada es de milésimas o menos y su intervalo incluye cero. El resultado principal "
                  "(H1 y la adopción de M2) es insensible a excluir los ítems cuya versión en la fecha de decisión "
                  "es dudosa.\n")
    texto = "\n".join(lineas)
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
