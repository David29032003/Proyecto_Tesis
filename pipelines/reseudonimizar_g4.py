# Reseudonimización de la evidencia por consulta (dictamen G4).
#
# El CSV docs/correccion/metricas_por_consulta_protegidas.csv traía el id con sha256('E3'||ruc)[:16]: un hash SIN
# clave, reversible por fuerza bruta sobre los ~18,5 M de RUC del padrón. Este script lo regenera desde la misma
# fuente que reproduce el Cuadro 7 (experimentos/{m2,baselines}/por_consulta.parquet), pero seudonimizando el RUC
# con HMAC-SHA-256 y la clave secreta local (data/secreto_hmac.key, no versionada). El id deja de ser reversible.
#
# El agrupamiento por proveedor se conserva 1:1 (cada actor -> un id HMAC), así que el bootstrap agrupa el mismo
# particionado y el Cuadro 7 no cambia. El script lo verifica: compara, contra el CSV anterior, el nº de filas, el
# nº de proveedores y las medias de NDCG por corte (el único cambio permitido es la columna id_protegido).
#
#   python pipelines/reseudonimizar_g4.py        (o: make reseudonimizar-g4)

import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))

import numpy as np
import pandas as pd

from segmentos_adopcion import cargar  # misma fuente y mismo HMAC que B3

CSV = os.path.join(RAIZ, "docs", "correccion", "metricas_por_consulta_protegidas.csv")
COLS = ["id_protegido", "corte", "lunes", "con_historial", "ndcg10_m2", "ndcg10_m1"]


def main():
    previo = pd.read_csv(CSV) if os.path.exists(CSV) else None

    j = cargar().rename(columns={"ndcg@10_m2": "ndcg10_m2", "ndcg@10_m1": "ndcg10_m1"})
    nuevo = j[COLS].sort_values(["corte", "lunes", "id_protegido"]).reset_index(drop=True)

    if previo is not None:
        p = previo.copy()
        # el CSV anterior guardaba lunes con hora; normaliza para comparar
        p["lunes"] = pd.to_datetime(p["lunes"]).dt.strftime("%Y-%m-%d")
        n = nuevo.copy()
        n["lunes"] = pd.to_datetime(n["lunes"]).dt.strftime("%Y-%m-%d")
        print(f"filas: anterior={len(p)} nuevo={len(n)}")
        print(f"proveedores: anterior={p['id_protegido'].nunique()} nuevo={n['id_protegido'].nunique()}")
        for c in ["C1", "C2", "C3", "C4"]:
            a, b = p[p["corte"] == c], n[n["corte"] == c]
            print(f"  {c}: M2 {a['ndcg10_m2'].mean():.6f} -> {b['ndcg10_m2'].mean():.6f} | "
                  f"M1 {a['ndcg10_m1'].mean():.6f} -> {b['ndcg10_m1'].mean():.6f}")
        reversible = p["id_protegido"].astype(str).str.fullmatch(r"[0-9a-f]{16}").all()
        print(f"ids anteriores con forma de hash hex de 16: {reversible} (eran sha256('E3'||ruc), sin clave)")

    nuevo.to_csv(CSV, index=False)
    print(f"escrito {CSV} con id_protegido HMAC-SHA-256 ({len(nuevo)} filas, {nuevo['id_protegido'].nunique()} proveedores)")


if __name__ == "__main__":
    main()
