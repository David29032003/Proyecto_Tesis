# Recomendador de contrataciones públicas para MYPE

Proyecto de tesis: un sistema que recomienda a cada proveedor (por su RUC) los procedimientos de contratación del Estado peruano a los que le conviene postular. Usa los datos abiertos de CONOSCE (OECE) y el REMYPE (MTPE). Todo corre en local, con Parquet y DuckDB.

**Estado:** Fase 0 cerrada (2026-10-18). El resumen está en `docs/fase0/README.md`. Lo siguiente es la Fase 1: repositorio, ingesta y capa plata.

## Estructura

```
data/
  bronze/<fuente>/snapshot=<fecha>/   archivos originales, sin modificar (solo lectura)
  manifests/                          url, fecha, tamaño y sha-256 de cada archivo de bronze
  cache/eda/                          parquet del EDA (se puede borrar y regenerar)
docs/
  fase0/                              respuestas de la fase 0, condiciones de uso, decisión de producto
  adr/                                decisiones de arquitectura (ADR-001 a ADR-009)
  referencias/                        informe de auditoría y diagrama original
notebooks/
  01_eda_campos.ipynb                 EDA parte 1: campos útiles para el recomendador
  02_eda_fase0_fuentes.ipynb          EDA parte 2: tamaños, formatos, codificaciones, DuckDB y dudas temporales
pipelines/
  bronze_manifest.py                  genera y verifica el manifest de bronze
```

## Cómo correrlo

```
pip install pandas pyarrow duckdb python-calamine pymupdf matplotlib nbformat
python pipelines/bronze_manifest.py verificar
```

Después se abren los notebooks desde la carpeta `notebooks/`. El primero tarda unos 6 minutos la primera vez, porque arma la caché. El segundo tarda entre 7 y 10 minutos, porque carga todo bronze en DuckDB.

## Fuentes en bronze

- **Snapshot 2026-10-02:** PAC, convocatorias, adjudicaciones, ofertantes, proveedores (2018–2026), entidades contratantes y REMYPE (2 PDF de 2018).
- **Snapshot 2026-10-18:** procesos desiertos, procesos con nulidad, integrantes de consorcios (2018–2026) y sanciones (3 CSV).

Son 94 archivos. Detalle en `docs/fase0/dudas_temporales.md`.
