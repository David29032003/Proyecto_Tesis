# valida las tablas de plata (y de oro) contra su contrato con pandera
#
# uso: python pipelines/contratos.py            todas las tablas de plata
#      python pipelines/contratos.py items      una tabla
#      pipelines/oro.py lo llama con contracts/gold/_gold.yml y data/gold
#
# el contrato es dbt/models/silver/_silver.yml, el mismo archivo que usa dbt para sus pruebas. de ahi salen:
#   - las columnas exactas y en orden (asi no se cuela una columna de mas, por ejemplo un nombre de persona)
#   - el tipo de cada columna
#   - que columnas no pueden tener nulos (las que tienen la prueba not_null)
#   - los valores permitidos (accepted_values)
# la unicidad y las relaciones entre tablas las revisa dbt sobre la tabla completa; aca se valida por bloques
# para no cargar millones de filas de una vez.

import os, sys

import pandas as pd
import pandera.pandas as pda
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRATO = os.path.join(RAIZ, "dbt", "models", "silver", "_silver.yml")

TIPOS = {"varchar": pa.string(), "bigint": pa.int64(), "integer": pa.int32(), "boolean": pa.bool_(),
         "double": pa.float64(), "date": pa.date32(), "timestamp": pa.timestamp("us")}


def leer_contratos(ruta=CONTRATO):
    with open(ruta, encoding="utf-8") as f:
        return {m["name"]: m for m in yaml.safe_load(f)["models"]}


def esquema(modelo):
    columnas = {}
    for c in modelo["columns"]:
        pruebas = c.get("data_tests", [])
        nombres = [p if isinstance(p, str) else next(iter(p)) for p in pruebas]
        checks = []
        for p in pruebas:
            if isinstance(p, dict) and "accepted_values" in p:
                args = p["accepted_values"].get("arguments", p["accepted_values"])
                checks.append(pda.Check.isin(args["values"]))
        columnas[c["name"]] = pda.Column(pd.ArrowDtype(TIPOS[c["data_type"]]), nullable="not_null" not in nombres,
                                         checks=checks)
    return pda.DataFrameSchema(columnas, strict=True, ordered=True, name=modelo["name"])


def validar(tabla, modelo, carpeta, bloque=500_000):
    ruta = os.path.join(carpeta, tabla + ".parquet")
    if not os.path.exists(ruta):
        return {"tabla": tabla, "filas": 0, "errores": [f"no existe {ruta}"]}
    s = esquema(modelo)
    filas, errores = 0, []
    for lote in pq.ParquetFile(ruta).iter_batches(batch_size=bloque):
        df = pa.Table.from_batches([lote]).to_pandas(types_mapper=pd.ArrowDtype)
        filas += len(df)
        try:
            s.validate(df, lazy=True)
        except pda.errors.SchemaErrors as e:
            casos = e.failure_cases
            for (col, check), grupo in casos.groupby(["column", "check"], dropna=False):
                errores.append(f"{col}: {check} ({len(grupo)} casos, ej. {grupo['failure_case'].head(3).tolist()})")
            break
    return {"tabla": tabla, "filas": filas, "errores": errores}


def main(tablas=None, carpeta=None, contrato=CONTRATO):
    carpeta = carpeta or os.path.join(RAIZ, "data", "silver")
    contratos = leer_contratos(contrato)
    resultados = []
    for tabla in tablas or sorted(contratos):
        r = validar(tabla, contratos[tabla], carpeta)
        estado = "ok" if not r["errores"] else "NO CUMPLE"
        print(f"{tabla:22s} {r['filas']:>10,} filas  {estado}")
        for e in r["errores"]:
            print("     ", e)
        resultados.append(r)
    return resultados


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    resultados = main(sys.argv[1:] or None)
    if any(r["errores"] for r in resultados):
        sys.exit("ERROR: hay tablas que no cumplen su contrato")
