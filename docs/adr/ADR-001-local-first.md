# ADR-001: Local-first como implementación de referencia

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

La arquitectura original (`docs/referencias/arquitectura_original_aws.png`) proponía un lakehouse en AWS con S3, Iceberg, Glue, Lambda, EventBridge y Athena. El informe de auditoría (H-06, H-08) recomienda empezar local y decidir la nube solo con evidencia.

Lo medido en la Fase 0 (notebook `02_eda_fase0_fuentes.ipynb`):

- Bronze completo: 94 archivos de 11 fuentes, 1.08 GB, 5.4 millones de filas.
- Cargar en DuckDB los 72 Excel y los 4 CSV toma entre 1 y 2 minutos, según la carga de la máquina. Pasar a texto los PDF del REMYPE toma entre 40 segundos y 1.5 minutos más.
- La misma información en Parquet se lee completa en unos 10 segundos.
- Todo corre en mi laptop: Ryzen 7, 15 GB de RAM, sin GPU.
- Los datos se publican una vez al mes. No hace falta ingesta en tiempo real.

## Decisión

- Todo el proyecto corre en una sola máquina, con sistema de archivos local + Parquet + DuckDB. En la Fase 1 se agregan dbt-duckdb, pytest y Pandera, y MLflow local para los experimentos.
- Bronze guarda los archivos originales sin tocarlos, en `data/bronze/<fuente>/snapshot=<fecha>/`, como solo lectura y con su manifest (SHA-256, tamaño, URL, fecha) en `data/manifests/`. No se usa Iceberg ni MinIO en bronze.
- Plata y oro serán Parquet generado desde bronze con un comando. Si se borra plata, se vuelve a construir igual.
- No se usa ningún servicio de AWS en las fases 0 a 3.
- La descarga es manual, una vez al mes, guardando cada snapshot aparte. Un archivo de un año pasado puede cambiar entre descargas, porque el portal lo actualiza hacia atrás.

## Consecuencias

- El proyecto se puede reproducir en cualquier laptop sin cuentas ni costos de nube.
- El respaldo es manual: copia de `data/bronze` y `data/manifests` a un disco externo.
- No hay ejecución automática 24/7. Si alguna vez hace falta, se evalúa con los criterios del ADR-009.
- Los nombres de capas, tablas y columnas deben pensarse para que una migración futura cambie dónde corre el pipeline y no qué significa cada tabla.
