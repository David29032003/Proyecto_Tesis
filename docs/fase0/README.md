# Fase 0: resumen

Fecha de cierre: 2026-10-18. Sigue el orden que propuso el asesor a partir del informe de auditoría (`docs/referencias/Informe_Auditoria_Consolidado_Recomendador_MYPE_Peru.pdf`).

## 1. Snapshots archivados

Están en `data/bronze/<fuente>/snapshot=<fecha>/`, sin modificar y como solo lectura. Son 94 archivos de 11 fuentes, en dos snapshots:

- **2026-10-02:** PAC, convocatorias, adjudicaciones, ofertantes, proveedores (2018–2026), entidades y REMYPE.
- **2026-10-18:** procesos desiertos, procesos con nulidad, integrantes de consorcios (2018–2026) y sanciones (3 CSV más el PDF de características).

Detalles:

- Los archivos se movieron desde las carpetas donde se descargaron, sin copiarlos. Con SHA-256 se comprobó que no cambió ningún byte.
- El manifest con URL, fecha de descarga, tamaño y SHA-256 está en `data/manifests/`: uno por archivo (`.json`) y uno consolidado (`bronze_manifest.csv`).
  - Lo genera `python pipelines/bronze_manifest.py`.
  - `python pipelines/bronze_manifest.py verificar` revisa que nada haya cambiado.
- Falta la URL de origen de los PDF del REMYPE, porque no se registró al descargarlos.
- No se descargó la conformación jurídica del RNP, a propósito: solo tiene datos personales y no se usa.
- Desde ahora conviene guardar cada mes un snapshot nuevo del PAC y de las sanciones, porque su historia no existe en el portal.

## 2. Las cuatro dudas temporales

Respuestas completas en `dudas_temporales.md`. En corto:

1. **PAC:** solo trae la última versión. No es reconstruible hacia atrás.
2. **REMYPE:** sin fecha de corte formal ni historial. Solo la fecha de acreditación, para 2008–2017.
3. **Convocatoria:** solo procesos adjudicados (100 %). Desiertos y nulos ya están en bronze y aportan cerca de 3 de cada 10 candidatos por semana.
4. **Sanciones:** sí se descargan de forma masiva. Traen una ventana de 4 años (no solo las vigentes, como dice el portal), así que se pueden usar as-of desde octubre de 2022. **RNP:** solo hay conformación jurídica, sin vigencia ni capítulos.

También se verificó que el archivo de integrantes de consorcios solo trae los consorcios que ganaron.

## 3. EDA extendido y condiciones de uso

- `notebooks/02_eda_fase0_fuentes.ipynb` cubre:
  - Inventario de las 11 fuentes.
  - Validación de formatos.
  - Codificaciones (los CSV son Windows-1252) y formatos de fecha.
  - Tiempos de carga en DuckDB.
  - Verificación de las cuatro dudas y de los consorcios.
  - Tamaño del conjunto de candidatos.
- `condiciones_uso.md`: lo que dice el portal (sin licencia declarada, actualización mensual, datos que cambian hacia atrás) y la clasificación preliminar de datos personales.
- `evidencia_portal/`: capturas del 18 de octubre de la portada ("Actualizado al 30 de setiembre del 2026") y de la nota "¡Importante!".

## 4. ADR

Los nueve están en `docs/adr/`, aceptados. El 8 y el 9 son de un párrafo porque no hay API.

## 5. Producto

Producto B (convocatoria abierta) como núcleo. El Producto A (PAC) queda como trabajo futuro, guardando snapshots desde ahora. Sin API ni piloto. Ver `decision_producto.md`.

Aceptado por el asesor (confirmación verbal registrada el 2026-10-18).

## Gate de salida

| Punto | Estado |
|---|---|
| Producto | B, aceptado |
| Usuario | Proveedor identificado por RUC; el consorcio no es usuario (ADR-002, ADR-005) |
| Ítem | (código de convocatoria, n.º de ítem), bienes y servicios, procesos competitivos |
| decision_time | Cada lunes, `query_id = (actor_id, lunes)` (ADR-004) |
| Fuente de candidatos | Ítems abiertos en t, de convocatorias + desiertos + nulos, todos ya en bronze (ADR-004) |

**La Fase 0 está cerrada.** No queda ambigüedad en ninguno de los cinco puntos.

## Lo que queda como limitación declarada (no bloquea la Fase 1)

- PAC antes de octubre de 2026: no evaluable.
- MYPE: solo se puede afirmar para empresas acreditadas en el REMYPE entre 2008 y 2017.
- Sanciones terminadas antes de octubre de 2022 y sanciones anuladas: no están.
- Vigencia del RNP: no verificable.
- Procesos cancelados o en marcha al corte: no están en ninguna fuente.
- Consorcios que perdieron: no se sabe quiénes los formaban.
- URL de origen del REMYPE: no registrada.

## Detalles opcionales

- Captura del pie de la portada (aviso de derechos reservados).
- Escribir a sugerencias_conosce@oece.gob.pe para preguntar la licencia de los datos.

## Lo que se sacó de la carpeta del proyecto (el 2026-10-11)

Fue a la Papelera de reciclaje:

- `data/bronce/`: copia anterior de bronze con otra estructura.
- `pipeline/bronce.py`: el script anterior.
- `Campos_del_proyecto.xlsx`: se basaba en un alcance que el informe cambió. Se rehará en la Fase 1 con los contratos de datos.

Además:

- El notebook del EDA pasó a `notebooks/01_eda_campos.ipynb` y ahora lee desde `data/bronze/`.
- La caché Parquet del EDA pasó a `data/cache/eda/` (regenerable).
- El informe y el diagrama original pasaron a `docs/referencias/`.
