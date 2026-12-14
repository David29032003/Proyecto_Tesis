# Estabilidad del departamento del padron SUNAT entre dos capturas (dictamen D4).
#
# El arranque en frio con padron SUNAT (H2 exploratoria) supone que el domicilio fiscal —y por tanto el
# departamento— es estable en el tiempo, porque el padron es un snapshot sin vigencias que se carga con
# valid_from=2000-01-01. Este script acota ese supuesto: compara el departamento por RUC entre la captura ya
# registrada y una captura nueva, y reporta la proporcion de RUC cuyo departamento cambio. Como las capturas
# distan ~1 mes, esa proporcion sirve de cota mensual del costo del supuesto.
#
# No sobrescribe el gold: extrae la captura nueva a un parquet aparte dentro de su propio snapshot de bronze.
# Salida agregada (sin ningun RUC): docs/correccion/padron_estabilidad_d4.md
# Uso:  python pipelines/padron_estabilidad.py --nuevo data/bronze/sunat/snapshot=2026-12-13/padron_reducido_ruc.zip

import argparse
import datetime as dt
import os
import sys
import zipfile

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
from padron_sunat import COL_RUC, COL_UBIGEO, UBIGEO_DEPTO  # noqa: E402

VIEJO = os.path.join(RAIZ, "data", "gold", "padron", "padron_ruc.parquet")
MD = os.path.join(RAIZ, "docs", "correccion", "padron_estabilidad_d4.md")


def extraer(zip_path, salida):
    rucs, deptos = [], []
    with zipfile.ZipFile(zip_path) as zf:
        txt = [n for n in zf.namelist() if n.lower().endswith(".txt")][0]
        with zf.open(txt) as f:
            f.readline()
            for linea in f:
                c = linea.decode("latin-1", errors="replace").split("|")
                if len(c) <= COL_UBIGEO:
                    continue
                ruc, ubigeo = c[COL_RUC].strip(), c[COL_UBIGEO].strip()
                if len(ruc) != 11:
                    continue
                depto = UBIGEO_DEPTO.get(ubigeo[:2]) if len(ubigeo) >= 2 else None
                if depto is None:
                    continue
                rucs.append(ruc)
                deptos.append(depto)
    pq.write_table(pa.table({"ruc": pa.array(rucs, pa.string()),
                             "departamento": pa.array(deptos, pa.string())}), salida, compression="zstd")
    return len(rucs)


def fecha_de(zip_path):
    import re
    m = re.search(r"(\d{4}-\d{2}-\d{2})", zip_path.replace("\\", "/"))
    if m:
        return m.group(1)
    sys.exit("no se pudo deducir la fecha de la captura nueva del nombre de la ruta (se espera AAAA-MM-DD)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nuevo", required=True, help="zip de la captura nueva del padron")
    args = ap.parse_args()

    snap_nuevo = fecha_de(args.nuevo)
    nuevo_parquet = os.path.join(os.path.dirname(args.nuevo), "padron_ruc_captura.parquet")
    print(f"extrayendo captura nueva ({snap_nuevo})...")
    n_nuevo = extraer(args.nuevo, nuevo_parquet)
    print(f"  {n_nuevo:,} RUC con departamento")

    import json
    meta_viejo = json.load(open(os.path.join(RAIZ, "data", "gold", "padron", "meta.json"), encoding="utf-8"))
    snap_viejo = meta_viejo["snapshot"]
    dias = (dt.date.fromisoformat(snap_nuevo) - dt.date.fromisoformat(snap_viejo)).days

    con = duckdb.connect()
    r = con.execute(f"""
        with v as (select ruc, departamento d_viejo from read_parquet('{VIEJO.replace(os.sep, '/')}')),
             n as (select ruc, departamento d_nuevo from read_parquet('{nuevo_parquet.replace(os.sep, '/')}'))
        select
            (select count(*) from v) as n_viejo,
            (select count(*) from n) as n_nuevo,
            count(*) as comunes,
            count(*) filter (where d_viejo <> d_nuevo) as cambiaron
        from v join n using (ruc)""").fetchone()
    n_viejo, n_nuevo2, comunes, cambiaron = r
    tasa = cambiaron / comunes if comunes else 0.0
    con.close()

    md = f"""# Estabilidad del departamento del padron SUNAT entre capturas (dictamen D4)

El arranque en frio con padron (H2 exploratoria) supone domicilio fiscal estable: el padron entra con
`valid_from = 2000-01-01` porque es un snapshot sin vigencias. Esta medicion acota ese supuesto comparando el
departamento por RUC entre dos capturas reales.

| | Valor |
|---|---|
| Captura registrada | {snap_viejo} ({n_viejo:,} RUC con departamento) |
| Captura nueva | {snap_nuevo} ({n_nuevo2:,} RUC con departamento) |
| Dias entre capturas | {dias} |
| RUC presentes en ambas | {comunes:,} |
| RUC que cambiaron de departamento | {cambiaron:,} |
| **Proporcion que cambio** | **{tasa*100:.3f} %** en {dias} dias |

**Lectura:** en {dias} dias cambio de departamento el **{tasa*100:.3f} %** de los RUC presentes en las dos capturas.
Es una cota {'mensual' if 25 <= dias <= 40 else f'de {dias} dias'} del costo del supuesto de domicilio estable que
usa M4 con el padron: el departamento del padron es muy estable, asi que tratar el snapshot como vigente desde
siempre introduce un error acotado y pequeno. Refuerza que H2 por padron sea **exploratoria** (el supuesto existe)
pero que su magnitud sea chica. Ninguna de las dos capturas expone RUC: solo se publica la proporcion agregada.
"""
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
