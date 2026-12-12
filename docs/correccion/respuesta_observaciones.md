# Respuesta a las observaciones del dictamen (Entregable 3)

Autor: David Reeves Goñi. Fecha: 2026-12-05.

Por cada observación del dictamen se indican cuatro campos: **hallazgo atendido**, **decisión adoptada**,
**ubicación del cambio** y **evidencia verificable**. La evidencia detallada está en `docs/correccion/`. Todas las
cifras corregidas provienen de reentrenar la escalera con la selección de entrenamiento corregida; los datos de
evaluación no cambiaron (se verificó que los archivos de `data/gold/features/evaluacion/` quedan byte-idénticos),
así que las diferencias vienen del modelo, no de los datos de prueba.

Resumen: la corrección de la fuga de selección mueve los NDCG en el orden de las milésimas y **no altera ninguna
decisión de adopción ni ninguna conclusión** del trabajo (M2 y M4 adoptados; M3, M5 y M6 rechazados).

---

## Observación 1 — El corte temporal debe proteger la selección de ejemplos

- **Hallazgo atendido.** La muestra de entrenamiento se armaba antes de aplicar el límite del corte: una oferta
  conocida después de `c` podía meter a un actor al cupo (desplazando a uno válido) y dar "pase libre" a un ítem
  como positivo. El defecto estaba en la *selección*, no en las features.
- **Decisión adoptada.** El entrenamiento pasa a ser **por corte**, con la muestra, los candidatos y la etiqueta
  elegidos *as-of* el límite del corte. Las features siguen siendo as-of el lunes. Se agregó una regresión que
  modifica solo el futuro y verifica que la muestra no cambia.
- **Ubicación del cambio.** `pipelines/asof_muestreo.sql` (macros `activos_asof`, `etiquetas_asof`);
  `pipelines/oro.py` (consultas de entrenamiento por corte); `ml/features.py`, `ml/modelos.py` (lectura por corte).
  Regresión en `tests/temporal/test_muestreo_asof.py`.
- **Evidencia verificable.** `docs/correccion/medicion_fuga_muestreo.md`: el defecto afecta 0.5–1.5 % de los
  actores y 0.8–1.9 % de los pares por corte, con cero pares mal etiquetados. 5 pruebas de regresión
  (invariancia al futuro, evento en el límite, el mismo lunes con muestras distintas en dos cortes).

## Observación 2 — Reconstruir la comparación y evaluar H1

- **Hallazgo atendido.** Había que reconstruir la comparación M2 vs M1 con la muestra corregida, separar la
  hipótesis H1 (15 % relativo) del criterio de adopción, y conservar las cifras históricas.
- **Decisión adoptada.** Se reentrenó y reevaluó todo; se reporta la tabla corregida junto a la columna histórica.
  H1 y el criterio de adopción se evalúan por separado.
- **Ubicación del cambio.** Reentrenamiento vía `make modelos fase3b` (experimentos regenerados); tabla comparativa
  en `docs/correccion/resultados_corregidos.md`.
- **Evidencia verificable.** M2 en C1–C4: **0.4976 → 0.4973** (+19.9 % sobre M1; histórico +20.0 %). El intervalo
  de la diferencia excluye 0 en los cuatro cortes y ningún segmento cae más de 5 %. H1 (≥15 %) se cumple. M2 sigue
  adoptado.

## Observación 3 — La población evaluada y la etiqueta de relevancia

- **Hallazgo atendido.** No mezclar la población evaluada con los 136 974 RUCs; reportar por condición y por
  historial; contrastar promedio por consulta vs por proveedor; revisar la dirección del sesgo de recall (p. 29);
  ajustar título/objetivo/conclusiones y no presentar ahorro de tiempo ni efecto económico como resultados.
- **Decisión adoptada.** La población evaluable son los **proveedores participantes** (los que ofertaron):
  **26 000 consultas / 11 499 proveedores únicos** en C1–C4. Se reportan segmentos y los dos promedios. Se corrige
  la afirmación de que la etiqueta "subestima" el recall (puede ir en cualquier dirección). Se mueven ahorro de
  tiempo y efecto económico a la motivación.
- **Ubicación del cambio.** `docs/correccion/poblacion_y_etiqueta.md`. En el manuscrito: título/objetivo/
  conclusiones (pendiente de volcar al LaTeX).
- **Evidencia verificable.** Promedio por consulta M2 = 0.4973 vs por proveedor = 0.4746 (M2 − M1 se mantiene,
  +19.9 % vs +19.4 %). Segmento dominante: "sin información" de MYPE (64 %); frío: 7 %. Verificado que "resto" es
  geográfico (el caso de departamento desconocido es 18/41 757).

## Observación 4 — Arranque en frío: dos corridas sobre el mismo C5

- **Hallazgo atendido.** Reconstruir la cronología de las corridas; delimitar la segunda como exploratoria (el
  padrón es snapshot de nov-2026 usado para decisiones de jun/jul-2026); reportar el absoluto junto al relativo;
  validar que la ventaja es específica del modelo frente a líneas base simples; separar región conocida,
  desconocida y disponible solo después del corte.
- **Decisión adoptada.** Se reporta la cronología (3 corridas), se delimita la corrida con padrón como
  **exploratoria**, se agregan las líneas base (coincidencia simple, popularidad regional, M4 sin región) y el
  desglose por procedencia de la región. Se reporta la diferencia absoluta (+0.0837) junto a la relativa (+589 %).
- **Ubicación del cambio.** `docs/correccion/arranque_frio_cronologia.md`; análisis sobre
  `data/experimentos/frio/`.
- **Evidencia verificable.** M4 vs M2 en C5 frío: +0.0837 [+0.0560, +0.1146] (adoptado). **M4 le gana a la
  coincidencia simple: +0.0337 [+0.0060, +0.0608]** (el intervalo excluye 0 → ventaja específica). La popularidad
  regional es inútil (−0.0119). La ventaja se concentra en las 193/311 consultas con región solo-padrón
  (exploratoria); con región verificable (REMYPE/onboarding) son 22 consultas.

## Observación 5 — Correspondencia entre fundamentos, fórmulas y código

- **Hallazgo atendido.** La fórmula del TF-IDF no coincide con el código; los pesos de atribución se describían
  como descuento por antigüedad; el denominador del 14.3 % no estaba especificado; faltaba aislar la similitud a
  solas y una referencia lineal; explicar el contraejemplo de MMR; un ejemplo a mano; y el costo.
- **Decisión adoptada.** Se corrige la fórmula (frecuencia sublineal, IDF suavizada, normalización L2); se corrige
  la descripción de los pesos (directa 1.0 / consorcio 0.5, sin antigüedad); se especifican los denominadores; se
  agregan el ranking por similitud a solas, la referencia lineal, el ejemplo a mano y el costo; se aclara la matriz
  50×50 de MMR y que lo de M3 es plausible, no demostrado.
- **Ubicación del cambio.** `docs/correccion/correspondencia_codigo.md`. En el manuscrito: fórmulas y marco teórico
  (pendiente de volcar al LaTeX; incluye corregir la propia frase del marco que hablaba de "ofertas recientes").
- **Evidencia verificable.** A solas: BM25 0.3466 > TF-IDF 0.3291 > embedding 0.3221. Referencia lineal = 0.4203
  vs M2 (GBDT) = 0.4973: **la no linealidad aporta ≈ 0.077**. Ejemplo a mano verificado (NDCG@3 = 0.9197; con el
  desempate inverso, 0.6934). Denominadores: 12.5 % (modelo completo) y 14.3 % (modelo sin texto).

## Observación 6 — Incertidumbre, errores y antecedentes

- **Hallazgo atendido.** La prueba de permutación falla el criterio literal en C3/C4 y podía estar confundida por
  la selección contaminada; la superposición de intervalos del piloto diario no contrasta equivalencia; falta un
  análisis de errores reales; faltan la comparación crítica de antecedentes, la atribución de REMYPE y las fuentes
  de las cifras de la p. 4.
- **Decisión adoptada.** Se reexamina la permutación con la muestra ya corregida (sigue colapsando → sin fuga). Se
  calcula la incertidumbre de la *diferencia* del piloto diario y se presenta como descriptivo. Se agrega un
  análisis de errores reales reproducible. Se agrega la tabla crítica de antecedentes. Se corrige la atribución de
  REMYPE y se marcan las cifras externas.
- **Ubicación del cambio.** `docs/correccion/incertidumbre_errores_antecedentes.md`.
- **Evidencia verificable.** Modelo barajado = 0.0057 (~1 % del real) tras corregir la selección. Piloto diario,
  diferencia otras−lunes = +0.0045 [−0.0061, +0.0160] (no distinguible de 0, pero no prueba equivalencia). Análisis
  de errores con posiciones M1/M2. REMYPE: la URL es de `trabajo.gob.pe` (MTPE), no PRODUCE **(pendiente de
  confirmar contra la norma; la verificación web automática falló)**. "≈2 500 ítems/lunes" respaldada (mediana
  2 451); "1 millón/año" y "95 % MYPE" son externas y deben citar su fuente.

## Observación 7 — Correctitud del software y reproducibilidad

- **Hallazgo atendido.** `matriz` solo comprobaba el conteo; el servicio podía ordenar distinto que la evaluación
  en empates; `pip install -e .` fallaba; faltaba documentar entorno, huellas, semillas, métricas protegidas y la
  procedencia; no se resolvía `fbd14b9` ni estaban los archivos por consulta.
- **Decisión adoptada.** Se endurece `matriz` (identidad de celdas) con pruebas; se **encontró y corrigió** un bug
  real de orden evaluación/servicio (sort inestable); se arregla la instalación editable; se entregan entorno,
  comandos, semillas, huellas, métricas pareadas protegidas y el registro de una corrida; se explica que los datos
  no se versionan por licencia (no se perdieron, se regeneran).
- **Ubicación del cambio.** `ml/evaluacion.py` (`matriz`), `tests/unit/test_metricas.py` (+3),
  `servicio/recomendador.py` (orden estable), `tests/unit/test_servicio.py` (+1), `pyproject.toml`.
- **Evidencia verificable.** `docs/correccion/reproducibilidad.md`, `huellas_corrida.json`,
  `metricas_por_consulta_protegidas.csv` (26 000 consultas con RUC hasheado), `registro_corrida_servicio.json`.
  Suite: **91 pruebas aprobadas, 1 deseleccionada**. La prueba `test_servir_da_el_mismo_ORDEN_que_la_evaluacion`
  detectó el bug antes de corregirlo.

---

## Conclusiones que quedan limitadas (para la discusión)

- **Selección de población:** los resultados describen a proveedores participantes, no a las MYPE en general.
- **Exposición:** evaluación offline; sin piloto. No se afirman ahorro de tiempo ni efecto económico.
- **Censura de C5:** etiquetas incompletas; el arranque en frío con padrón es exploratorio.
- **Dependencia entre consultas:** toda la incertidumbre usa bootstrap por proveedor.

## Pendientes declarados (no cerrados en estos documentos)

- Confirmar a mano la atribución institucional de REMYPE contra la norma (la verificación automática falló).
- Citar la fuente de las cifras externas de la p. 4 ("1 millón de oportunidades", "95 % MYPE").
- Citar textualmente las afirmaciones atribuidas a García Rodríguez et al. y Nai et al.
- Volcar al manuscrito LaTeX los números y correcciones de texto (es la entrega del PDF corregido).

## Procedencia y reproducibilidad

Corrida corregida construida sobre el árbol de trabajo encima del commit `7aa8768` con los cambios de los puntos
1–7. Entorno: Python 3.10.11, duckdb 1.5.6, lightgbm 4.6.0, scikit-learn 1.7.1. Cadena:
`make verificar → plata → oro texto features → modelos fase3b reporte`. Huellas exactas en
`docs/correccion/huellas_corrida.json`.
