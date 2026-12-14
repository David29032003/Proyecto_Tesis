# Prueba de equivalencia del piloto diario (dictamen F2).
#
# El piloto diario reevalua el corte C1 con 39 fechas de decision (13 lunes + 26 no-lunes). La pregunta no es si
# lunes y no-lunes difieren, sino si son equivalentes dentro de un margen de interes practico. Se contrasta con TOST
# (two one-sided tests) sobre la diferencia de NDCG@10 (otras fechas - lunes), con margen +/-0.02 y bootstrap por
# proveedor (resamplea actores con todas sus consultas en ambos grupos). El margen 0.02 es post-hoc, no pre-registrado.
#
#   python ml/equivalencia_f2.py        (o: make equivalencia-f2)

import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)

import numpy as np
import pandas as pd

DIARIO = os.path.join(RAIZ, "data", "experimentos", "diario", "por_consulta.parquet")
MD = os.path.join(RAIZ, "docs", "correccion", "equivalencia_diaria_f2.md")
DELTA = 0.02
B, SEMILLA = 10000, 0


def main():
    d = pd.read_parquet(DIARIO)
    d = d[d["modelo"] == "M2"].copy()
    d["lunes"] = pd.to_datetime(d["lunes"])
    d["es_lunes"] = d["lunes"].dt.weekday == 0

    lun = d[d.es_lunes]["ndcg@10"].to_numpy()
    otr = d[~d.es_lunes]["ndcg@10"].to_numpy()
    dif_obs = otr.mean() - lun.mean()

    agg = d.groupby(["actor_id", "es_lunes"])["ndcg@10"].agg(["sum", "count"]).unstack("es_lunes", fill_value=0)
    sL, nL = agg[("sum", True)].to_numpy(), agg[("count", True)].to_numpy()
    sO, nO = agg[("sum", False)].to_numpy(), agg[("count", False)].to_numpy()
    P = len(sL)

    rng = np.random.default_rng(SEMILLA)
    difs = np.empty(B)
    for b in range(B):
        e = rng.integers(0, P, P)
        difs[b] = sO[e].sum() / nO[e].sum() - sL[e].sum() / nL[e].sum()
    ic90 = np.quantile(difs, [0.05, 0.95])
    ic95 = np.quantile(difs, [0.025, 0.975])
    p_tost = max(float(np.mean(difs <= -DELTA)), float(np.mean(difs >= DELTA)))
    dentro = bool(ic90[0] > -DELTA and ic90[1] < DELTA)

    md = f"""# Equivalencia del piloto diario (dictamen F2)

Generado por `ml/equivalencia_f2.py` (`make equivalencia-f2`). Corte C1 reevaluado con 39 fechas de decision; M2.

- Lunes: NDCG@10 medio = {lun.mean():.4f} ({len(lun)} consultas).
- Otras fechas: NDCG@10 medio = {otr.mean():.4f} ({len(otr)} consultas).
- Diferencia (otras $-$ lunes) = {dif_obs:+.4f}. Proveedores distintos: {P}.

## TOST con margen $\\pm${DELTA}

- IC90 de la diferencia (bootstrap por proveedor, B={B}): [{ic90[0]:+.4f}, {ic90[1]:+.4f}].
- IC95: [{ic95[0]:+.4f}, {ic95[1]:+.4f}].
- IC90 contenido en $(-{DELTA}, +{DELTA})$: **{'si' if dentro else 'no'}**.
- p de la prueba de equivalencia (lado mas desfavorable): **{p_tost:.4f}**.

**Lectura.** {'A ese margen se sostiene la equivalencia: decidir los lunes no cambia la calidad de forma relevante.' if dentro and p_tost < 0.05 else 'No se alcanza la equivalencia a ese margen.'} El margen de $\\pm${DELTA} se fijo despues de ver los datos (post-hoc), asi que la conclusion vale para ese umbral y no para uno mas estrecho.
"""
    with open(MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"escrito {MD}")
    print(f"dif={dif_obs:+.4f} IC90=[{ic90[0]:+.4f},{ic90[1]:+.4f}] p_TOST={p_tost:.4f} dentro={dentro}")


if __name__ == "__main__":
    main()
