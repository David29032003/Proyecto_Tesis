# Medición de la fuga por selección de la muestra de entrenamiento (dictamen A3)

Mide, en los datos reales y de forma **reproducible**, cuánto cambia la muestra de **entrenamiento** cuando se
selecciona *as-of* el límite del corte en lugar de con todas las ofertas. La corrección está en las macros
`activos_asof(t, d)` y `etiquetas_asof(t, d)` (`pipelines/asof_muestreo.sql`); la regresión que prueba la invariancia
al futuro está en `tests/temporal/test_muestreo_asof.py`.

Script: `pipelines/medicion_fuga.py` (`make medicion-fuga`). Reconstruye los dos mundos desde silver con las mismas
constantes del protocolo (200 plazas por lunes, orden determinista `md5(actor|lunes|'e')`, mismos impedidos) y
**se validó que el mundo corregido coincide, actor por actor, con `data/gold/consultas.parquet`**.

> Nota: este documento reemplaza una versión previa cuyos conteos se habían calculado contra la muestra con fuga ya
> materializada (sobrescrita al reentrenar) y no eran reproducibles. Los valores de aquí salen del script y son
> verificables. Son del mismo orden de magnitud y algo menores.

## Unidad y denominador

La unidad es la **plaza actor × lunes**, no el proveedor. Cada corte tiene 99 lunes de entrenamiento × 200 plazas =
**19 800 plazas**. Un mismo proveedor ocupa plazas en varios lunes, así que el porcentaje **no** es "% de
proveedores" (corrección pedida por A3). Se reporta:

- **en un sentido** = altas / plazas (= bajas / plazas, porque el cupo siempre se llena);
- **simétrico** = (altas + bajas) / plazas.

## Actores (composición de la muestra de entrenamiento)

| Corte | Plazas (200 × 99) | Altas | Bajas | En un sentido | Simétrico |
|---|---|---|---|---|---|
| V  | 19 800 | 95  | 95  | 0,48 % | 0,96 % |
| C1 | 19 800 | 125 | 125 | 0,63 % | 1,26 % |
| C2 | 19 800 | 77  | 77  | 0,39 % | 0,78 % |
| C3 | 19 800 | 43  | 43  | 0,22 % | 0,43 % |
| C4 | 19 800 | 69  | 69  | 0,35 % | 0,70 % |
| C5 | 19 800 | 29  | 29  | 0,15 % | 0,29 % |

"Alta" = plaza que la selección as-of ocupa y la selección con fuga no; "baja" = al revés. **Altas = bajas** en todos
los cortes porque el cupo de 200 siempre se llena: por cada actor contaminado que la selección con fuga mete (uno
cuya única oferta se conoció después de `c`), queda fuera un actor válido. El **tamaño** de la muestra no cambia;
cambia su **composición**, entre **0,15 % y 0,63 % en un sentido** (0,29 %–1,26 % simétrico) según el corte. El
efecto es mayor en los cortes tempranos (V, C1), donde la ventana de entrenamiento es más reciente respecto del
snapshot, y baja hacia C5.

Archivo de diferencias: `docs/correccion/fuga_diff_actores.csv` (876 filas), una por plaza que cambia, con la clave
del actor **seudonimizada por HMAC-SHA-256** con clave secreta local no publicada (`data/secreto_hmac.key`,
gitignored; dictamen G4). Columnas: `corte, lunes, actor_seudonimo, tipo` (alta|baja).

## Cambios de etiqueta: cero

Para todo par (lunes, actor, ítem) presente en los dos mundos, la etiqueta `y` que entrena al modelo es **idéntica**.
La razón es de construcción: `ml/modelos.py` recalcula `y = (ofertó) y (conocida_desde ≤ c)` al entrenar, así que
una oferta conocida después de `c` ("pase libre" en la fuente) **ya se corrige aguas abajo** y nunca entrena como
positivo. El defecto no deja pares mal etiquetados; deja mal la **selección** (qué filas están). Esta invariancia al
futuro la fija la regresión `tests/temporal/test_muestreo_asof.py`.

## Parquet de evaluación: invariantes a la corrección

La corrección afecta **solo** a la muestra de entrenamiento. La selección de evaluación usa la población observada
(la verdad), sin el límite `c`: en `ml/features.py` el filtro as-of del corte se aplica únicamente cuando
`entren = (rol == "entrenamiento")`, y las macros `activos_asof`/`etiquetas_asof` solo se invocan para
entrenamiento (`pipelines/oro.py`). Por tanto los Parquet de evaluación son **byte a byte idénticos** antes y después
de la corrección, por construcción, no por coincidencia.

Sus huellas SHA-256 completas (los 65 lunes de evaluación) están en `docs/correccion/huellas_evaluacion.csv` y en el
manifiesto único (`docs/correccion/manifest.json`). El "antes" coincide con el "después" por la razón de código
anterior; no existe un conjunto de evaluación distinto que firmar.

## Reproducir

```
make medicion-fuga        # tabla de actores + docs/correccion/fuga_diff_actores.csv
make manifiesto           # huellas completas de todos los artefactos, incluidos los de evaluación
```

El script no toca modelos: solo cuenta selección. Las macros corregidas están en `pipelines/asof_muestreo.sql` y la
regresión de invariancia al futuro en `tests/temporal/test_muestreo_asof.py`.
