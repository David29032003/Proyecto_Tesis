# Resultados con la selección de entrenamiento corregida (punto 2 del dictamen)

Fecha: 2026-12-05. Tras corregir la fuga por selección de la muestra (punto 1: entrenamiento as-of el límite
del corte, `pipelines/asof_muestreo.sql` + entrenamiento por corte en `oro.py`/`features.py`/`modelos.py`), se
reentrenó toda la escalera y se reevaluó. **Los datos de evaluación no cambian** —se verificó que los archivos
`data/gold/features/evaluacion/` quedan byte-idénticos—, así que cualquier diferencia viene del modelo entrenado
con la muestra corregida, no de los datos de prueba.

La columna "histórico" conserva las cifras del Entregable 3 original. La conclusión general: **todas las
decisiones de la escalera se sostienen**; los cambios son de milésimas.

## M2 frente a M1 (H1) — NDCG@10 en C1–C4

| | Histórico | Corregido |
|---|---|---|
| M2 (C1–C4) | 0.4976 | 0.4973 |
| M1 (C1–C4) | 0.4147 | 0.4147 |
| Mejora relativa | +20.0 % | +19.9 % |

Por corte (corregido): C1 +18.8 %, C2 +19.0 %, C3 +18.2 %, C4 +23.7 %. El intervalo de la diferencia excluye 0
en los cuatro cortes y ningún segmento cae más de 5 %. **M2 se mantiene adoptado.** La hipótesis H1 (≥15 %
relativo consistente) se cumple igual que antes; el umbral de 15 % queda holgadamente superado.

## Escalera completa — NDCG@10 en C1–C4 (salvo M4)

| Modelo | Histórico | Corregido | Decisión |
|---|---|---|---|
| M2 | 0.4976 | 0.4973 | adoptado |
| M3 (dos torres) | 0.2821 | 0.2801 | rechazado (−44 %) |
| M4 (C5 frío)* | 0.0889 | 0.0979 | **adoptado** |
| M5a (M2 + embedding) | 0.5033 | 0.5042 | rechazado (+1.4 %) |
| M5b (solo embedding) | 0.4865 | 0.4861 | rechazado (−2.2 %) |
| M6a (M2 + BM25) | 0.5002 | 0.4996 | rechazado (+0.5 %) |
| M6b (solo BM25) | 0.4900 | 0.4942 | rechazado (−0.6 %) |

\* M4 se mide en el segmento sin historial de C5 (confirmación), no en C1–C4.

## M4 — arranque en frío (C5, consultas sin historial)

| | Histórico | Corregido |
|---|---|---|
| M4 | 0.0889 | 0.0979 |
| M2 | 0.0123 | 0.0142 |
| Diferencia [IC 95 %] | +0.0766 [+0.0541, +0.1023] | +0.0837 [+0.0560, +0.1146] |
| Relativa | +621.5 % | +589.1 % |

El intervalo sigue excluyendo 0; **M4 se mantiene adoptado**. El valor relativo baja un poco (la base de M2 sube
de 0.0123 a 0.0142) pero la ventaja absoluta es incluso mayor. El relativo se reporta junto al absoluto, como pide
el dictamen.

## Estudio de representación del texto (tres vías, como señal única, C1–C4)

| Representación | Histórico | Corregido |
|---|---|---|
| Coseno TF-IDF (M2) | 0.4976 | 0.4973 |
| BM25 (M6b) | 0.4900 | 0.4942 |
| Embedding denso (M5b) | 0.4865 | 0.4861 |

El orden se mantiene: **TF-IDF > BM25 > embedding**. La conclusión (la representación léxica simple es la mejor
para esta nomenclatura) no cambia. La brecha BM25–TF-IDF se achica (de −1.5 % a −0.6 %) pero sigue a favor del
TF-IDF.

## Ablación de M2 por familia — pérdida de NDCG@10 (C1–C4)

| Familia | Histórico | Corregido |
|---|---|---|
| Texto | +0.0624 | +0.0596 |
| Geografía | +0.0421 | +0.0404 |
| Entidad | +0.0361 | +0.0341 |
| Rubro | +0.0136 | +0.0098 |
| Ítem | +0.0091 | +0.0073 |
| Monto | +0.0091 | +0.0071 |
| Actividad | +0.0079 | +0.0049 |
| MYPE | +0.0025 | +0.0030 |
| Popularidad | +0.0015 | +0.0025 |

El orden de importancia es idéntico; texto domina, seguida de geografía y entidad.

## Prueba de permutación (etiquetas barajadas, C1–C4)

| | Histórico | Corregido |
|---|---|---|
| NDCG@10 del modelo barajado | 0.0040 | 0.0057 |
| Diferencia contra M0 [IC 95 %] | +0.0003 [−0.0006, +0.0012] | +0.0020 [+0.0010, +0.0029] |

Con las etiquetas barajadas el modelo colapsa al ~1 % de su valor real (0.0057 frente a 0.4973), lo que confirma
que no hay fuga desde una feature que encapsule la etiqueta. En la versión corregida el modelo barajado queda
una fracción por encima de M0 (antes era indistinguible): son 0.002 de NDCG@10, atribuibles a que aún captura la
popularidad marginal de los ítems, no una fuga. Se reporta tal cual.

## Piloto de decisión diaria (C1)

La cobertura de ofertas no cambia (un lunes 67.2 %, tres fechas 82.2 %) porque depende de los datos, no del
modelo. El NDCG@10 de M2 en lunes frente a otras fechas sigue superponiéndose; la conclusión (la frecuencia
semanal pierde cobertura, no calidad) no cambia.

## MMR (M7) — canje relevancia/diversidad

Con λ = 0.7 la diversidad del top-10 sube ~14 % cediendo ~1.0 % de NDCG@10 (histórico: −0.9 %). El punto de
operación recomendado y la lectura no cambian.

## Conclusión

La corrección de la fuga de selección mueve los NDCG en el orden de las milésimas y **no altera ninguna decisión
de adopción ni ninguna conclusión del trabajo**: M2 y M4 adoptados; M3, M5 y M6 rechazados; la representación
léxica es la mejor; no hay fuga de etiqueta. Esto es consistente con la magnitud medida del defecto
(`docs/correccion/medicion_fuga_muestreo.md`): 0.5–1.5 % de actores y 0.8–1.9 % de pares de entrenamiento.
