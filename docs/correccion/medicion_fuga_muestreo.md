# Punto 1 del dictamen: medición de la fuga por selección de la muestra

Fecha: 2026-12-04. Mide, en los datos reales, cuánto cambia la muestra de **entrenamiento** cuando se
selecciona *as-of* el límite del corte en lugar de con todas las ofertas. Es la evidencia que pide el dictamen
("en los datos reales, cuenta por corte cuántos actores y pares se incorporan, se pierden o cambian de etiqueta").

La corrección está en las macros `activos_asof(t, d)` y `etiquetas_asof(t, d)` (`pipelines/asof_muestreo.sql`), y la
regresión que prueba la invariancia al futuro está en `tests/temporal/test_muestreo_asof.py` (5 pruebas). Los
scripts de esta medición no tocan modelos: solo cuentan selección.

## Qué se compara

- **Mundo actual**: la muestra que produjo el pipeline tal como está (`data/gold/consultas.parquet` para los
  actores; `data/gold/features/entrenamiento/` para los pares), con el filtro de `ml/modelos.py` aplicado para
  cada corte (ítems cerrados antes de `c`, se descartan las consultas sin positivo conocido en `c`).
- **Mundo corregido**: la selección rehecha *as-of* `c = inicio del corte`, con las mismas constantes del
  protocolo (200 actores por lunes, 100 negativos por consulta) y el mismo orden determinista por md5.

La única diferencia entre los dos mundos es **cuándo** se aplica el límite del corte: antes de muestrear
(corregido) o después (actual).

## Actores (muestra de entrenamiento, 99 lunes por corte)

| Corte | Actores (total) | Entran | Salen | % cambia |
|---|---|---|---|---|
| V  | 19 800 | 117 | 117 | 1.2 % |
| C1 | 19 800 | 144 | 144 | 1.5 % |
| C2 | 19 800 | 90  | 90  | 0.9 % |
| C3 | 19 800 | 59  | 59  | 0.6 % |
| C4 | 19 800 | 85  | 85  | 0.9 % |
| C5 | 19 800 | 46  | 46  | 0.5 % |

"Entran" = actores que la selección as-of incorpora y la actual no; "salen" = al revés. Entran = salen en todos
los cortes porque el cupo de 200 siempre se llena: por cada actor contaminado que la selección actual mete (uno
cuya única oferta se conoció después de `c`), queda fuera un actor válido. El **tamaño** de la muestra no cambia;
cambia su **composición**, entre 0.5 % y 1.5 % según el corte.

## Positivos con "pase libre" (cambio de etiqueta en la fuente)

| Corte | Positivos (actual) | Pase libre | Consultas afectadas | % de positivos |
|---|---|---|---|---|
| V  | 40 032 | 383 | 227 | 1.0 % |
| C1 | 39 538 | 327 | 247 | 0.8 % |
| C2 | 38 149 | 232 | 143 | 0.6 % |
| C3 | 37 199 | 122 | 92  | 0.3 % |
| C4 | 36 103 | 193 | 133 | 0.5 % |
| C5 | 35 859 | 98  | 70  | 0.3 % |

"Pase libre" = ítems que el actor ofertó pero cuya oferta se conoció **después** de `c`. En la fuente del mundo
actual entran como positivos (etiqueta as-of ∞) y por eso no compiten por el cupo de 100 negativos; en el mundo
corregido son negativos as-of `c` y compiten como cualquier otro. Afectan entre 70 y 247 consultas por corte.

## Pares de entrenamiento (exacto, post-filtro de modelos)

| Corte | Pares (actual) | Pares (corregido) | Entran | Salen | Cambian de etiqueta | % turnover |
|---|---|---|---|---|---|---|
| V  | 1 986 953 | 2 019 821 | 35 107 | 2 239 | 0 | 1.88 % |
| C1 | 1 986 539 | 2 019 440 | 34 840 | 1 939 | 0 | 1.85 % |
| C2 | 1 989 595 | 2 018 045 | 29 781 | 1 331 | 0 | 1.56 % |
| C3 | 2 000 786 | 2 017 159 | 18 002 | 1 629 | 0 | 0.98 % |
| C4 | 1 996 345 | 2 016 005 | 21 298 | 1 638 | 0 | 1.15 % |
| C5 | 2 003 398 | 2 015 814 | 14 150 | 1 734 | 0 | 0.79 % |

Dos lecturas importantes de esta tabla:

1. **Cambian de etiqueta = 0.** Para todo par (lunes, actor, ítem) presente en los dos mundos, la etiqueta `y`
   que entrena al modelo es idéntica. La razón: `ml/modelos.py` ya recalcula `y = (ofertó) y (conocida_desde ≤ c)`
   al entrenar, así que los "pases libres" de la fuente **ya se corrigen aguas abajo**. El defecto no deja pares
   mal etiquetados en el entrenamiento; deja mal la **selección** (qué filas están).

2. **El mundo corregido tiene más pares (entran ≫ salen).** No es solo el desplazamiento de actores. El pipeline
   actual muestrea 100 negativos *antes* de quitar los ítems que siguen abiertos en `c`, así que después del filtro
   le quedan algo menos de 100 por consulta; la selección corregida muestrea 100 *después* del filtro, así que
   completa el cupo. Es una diferencia de orden que mejora levemente el conjunto de negativos, no solo un arreglo
   de fuga. El turnover total de pares queda entre 0.8 % y 1.9 %.

## Conclusión

El defecto es real y se dispara en los datos reales, pero su magnitud es chica y consistente: **0.5–1.5 % de los
actores** y **0.8–1.9 % de los pares** de entrenamiento por corte, con **cero** pares mal etiquetados. El efecto
es mayor en los cortes tempranos (V, C1), donde la ventana de entrenamiento es más reciente respecto del snapshot
y hay más ofertas conocidas tarde, y baja hacia C5.

Esto anticipa que, al reentrenar con la selección corregida, los NDCG se moverán poco. Siguiendo el propio
dictamen, un resultado corregido —aunque sea algo menor— sostiene el trabajo mientras la selección quede limpia y
el cambio quede medido, que es lo que documenta este archivo.

## Reproducir

Las macros corregidas: `pipelines/asof_muestreo.sql`. La regresión de invariancia al futuro:
`tests/temporal/test_muestreo_asof.py`. Los conteos de este documento salen de recorrer, por corte, los lunes de
`protocolo.lunes_de_entrenamiento(corte)` comparando la muestra de `data/gold/consultas.parquet` y los archivos de
`data/gold/features/entrenamiento/` contra `activos_asof` / `etiquetas_asof` as-of `protocolo.inicio_de(corte)`.
