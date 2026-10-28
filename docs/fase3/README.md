# Fase 3: elegibilidad y ranker

Fecha: 2026-10-25. Sigue la hoja de ruta del informe (sección 12): reglas versionadas, LightGBM/LambdaRank, ablaciones y métricas de concentración. El gate de salida es "supera al baseline según un criterio predefinido en la mayoría de los cortes, sin degradación crítica de segmentos".

El criterio se fijó antes de correr cualquier modelo, en el ADR-010 (commit `505067a`). Todo lo que se eligió (hiperparámetros, el baseline B) salió del corte V. Los cortes C1–C4 se miraron una sola vez.

## Cómo correrlo

Con oro y features ya armados (Fase 2):

```
make m2            grilla en V, un modelo por corte y criterio (~8 min)
make ablacion      M2 sin cada familia de features (~22 min)
make m3            dos torres (~16 min)
make sensibilidad  features con la regla v2 y M2 con ellas (~12 min)
make reporte       docs/fase3/resultados.md
```

## 1. Reglas de elegibilidad versionadas

`rules/v1.yaml` tiene las reglas del ADR-006. Cada una trae `rule_id`, tipo (dura o blanda), nivel (ítem, proveedor o par), fuente, vigencia, `reason_code` y dónde está implementada.

| Regla | Tipo | Dónde se aplica |
|---|---|---|
| ítem abierto, proceso competitivo, bien o servicio | dura, de ítem | `items_abiertos(t)` (Fase 1) |
| proveedor no impedido (inhabilitación, multa con suspensión, mandato judicial) | dura, de proveedor | `sancionados_asof(t)` → tabla `elegibilidad` → `candidatos_de(actor, t)` |
| RNP vigente | dura, no verificable | se registra como `no_verificable` y no quita nada |
| distancia, monto frente al historial | blandas | features del ranker |

- La misma versión se usa al armar candidatos, al evaluar y, en la Fase 4, al servir. `pipelines/oro.py` guarda su sha-256 en el registro de cada corrida.
- 574 de 485 682 consultas posibles (0.12 %) eran de proveedores impedidos ese lunes. No se evalúan ni se les recomienda nada.
- Pruebas (`tests/elegibilidad/test_reglas.py`):
  - Cada regla tiene fuente, vigencia y `reason_code`, y la distancia nunca es dura.
  - Un proveedor impedido no recibe candidatos ese lunes, pero sí otros lunes, y una regla no verificable no quita candidatos.
  - Ninguna consulta evaluada es de un proveedor sancionado en su lunes. Esto se revisa con la macro de plata, independiente de cómo se armó oro.
  - Todo par puntuado es un ítem de `items_abiertos(t)`.

## 2. M2: LightGBM con LambdaRank

Las 44 features de la Fase 2. Cada consulta es un grupo de LambdaRank (`query_id = (proveedor, lunes)`, como pide H-02). La etiqueta es "presentó oferta" y se trunca en 20. Hay early stopping con los últimos 6 lunes de entrenamiento de cada corte.

- Grilla en V: `num_leaves` en {31, 63} × `min_data_in_leaf` en {50, 200}. Ganó 63 / 50, con NDCG@10 de 0.5016. Las cuatro quedaron entre 0.495 y 0.502, así que no es sensible a esto.
- Cada corte entrena con ~18 500 consultas y ~1.9 millones de filas, y usa entre 199 y 288 árboles. Cada entrenamiento tarda unos 20 s.

### Criterio de la Fase 3

B es M1 (el mejor de M0 y M1 en V).

| Corte | M2 | M1 | Diferencia [IC 95 %] | Relativa |
|---|---|---|---|---|
| C1 | 0.4723 | 0.3979 | +0.074 [+0.067, +0.081] | +18.7 % |
| C2 | 0.4542 | 0.3796 | +0.075 [+0.068, +0.081] | +19.6 % |
| C3 | 0.5545 | 0.4667 | +0.088 [+0.079, +0.096] | +18.8 % |
| C4 | 0.5093 | 0.4147 | +0.095 [+0.087, +0.102] | +22.8 % |
| C1–C4 | 0.4976 | 0.4147 | +0.083 [+0.079, +0.087] | +20.0 % |

- **Gana en los 4 cortes** con el intervalo por encima de 0. Pedía 3 de 4.
- **Ningún segmento cae.** Sube en todos: +16 % con 1–4 ofertas previas, +24 % con 50 o más, +20 % sin información MYPE, +23 % fuera de Lima.
- **Decisión: se adopta M2.** Es el modelo de la Fase 4.

En C1–C4, M2 tiene recall@10 de 0.65 y hitrate@10 de 0.71: en 7 de cada 10 consultas, al menos una oferta real está en su top-10. Con "ganó" como ganancia doble el NDCG@10 casi no cambia (0.494), así que no ordena peor lo que el proveedor terminó ganando.

### Concentración (H-10)

| Modelo | Cobertura | Gini ítems | Gini entidades | Top 1 % de ítems | Diversidad | Novedad |
|---|---|---|---|---|---|---|
| M2 | 0.857 | 0.594 | 0.764 | 9.9 % | 0.517 | 0.260 |
| M1 | 0.826 | 0.632 | 0.757 | 12.4 % | 0.373 | 0.198 |
| M0 | 0.055 | 0.982 | 0.936 | 68.1 % | 0.112 | 0.741 |

M2 no concentra más que M1: cubre más candidatos, reparte mejor la exposición entre ítems y pone más grupos de rubro distintos en cada lista. La concentración por entidad (Gini de 0.76) sale casi igual en los tres modelos personalizados y en el azar (0.69). Parece venir de cuántos ítems convoca cada entidad, no del modelo. No apliqué un límite global de exposición, como corrige el informe en H-10.

## 3. Ablación (H-03)

M2 reentrenado sin cada familia, con los mismos hiperparámetros. Es la pérdida de NDCG@10 en C1–C4: positivo quiere decir que la familia ayuda.

| Familia | Features | Pérdida [IC 95 %] | Relativa |
|---|---|---|---|
| texto | 1 | +0.062 [+0.059, +0.066] | 14.3 % |
| geografía | 4 | +0.042 [+0.038, +0.045] | 9.2 % |
| entidad | 4 | +0.036 [+0.033, +0.039] | 7.8 % |
| rubro | 7 | +0.014 [+0.012, +0.016] | 2.8 % |
| ítem | 8 | +0.009 [+0.008, +0.011] | 1.9 % |
| monto | 4 | +0.009 [+0.007, +0.011] | 1.9 % |
| actividad | 11 | +0.008 [+0.006, +0.010] | 1.6 % |
| MYPE | 3 | +0.003 [+0.001, +0.004] | 0.5 % |
| popularidad | 2 | +0.002 [+0.000, +0.003] | 0.3 % |

- Todas las familias ayudan con el intervalo por encima de 0. MYPE y popularidad casi no aportan, y en algún corte salen negativas.
- Lo que más pesa es **parecerse a lo que el proveedor ya hizo**: el texto, la entidad y el departamento. Coincide con el EDA, donde el 60 % repetía rubro y el 60 % repetía entidad.
- El texto pesa más que el código CUBSO y los grupos de rubro (familia "rubro"). El texto captura la similitud aunque el código sea otro, y el 41 % de los códigos aparece una sola vez.
- La importancia por ganancia de LightGBM dice lo mismo: `x_texto_cos` se lleva el 57 % de la ganancia y `x_depto_share` el 11 %.

## 4. M3: dos torres (gate del ADR-007)

PyTorch en CPU.

- Torre del ítem: texto en SVD de 64 dimensiones, embeddings de grupo de rubro, entidad, departamento y familia, objeto, monto y reconvocatoria.
- Torre del proveedor: el promedio de la torre del ítem sobre sus últimas 50 ofertas conocidas, más su perfil.
- Se entrena con softmax sobre los candidatos de cada consulta de entrenamiento, con las mismas consultas y el mismo filtro que M2.
- Grilla en V: dimensión 64, sin dropout.

| Corte | M3 | M2 | Diferencia [IC 95 %] | Relativa |
|---|---|---|---|---|
| C1 | 0.2539 | 0.4723 | −0.219 [−0.229, −0.207] | −46.2 % |
| C2 | 0.2433 | 0.4542 | −0.211 [−0.222, −0.201] | −46.4 % |
| C3 | 0.3307 | 0.5545 | −0.224 [−0.236, −0.211] | −40.4 % |
| C4 | 0.3006 | 0.5093 | −0.209 [−0.220, −0.197] | −41.0 % |
| C1–C4 | 0.2821 | 0.4976 | −0.216 [−0.222, −0.210] | −43.3 % |

- **No se adopta M3.** No mejora en ningún corte (pedía +5 % en 3 de 4) y el intervalo está todo por debajo de 0. Solo cumple la condición de no empeorar en proveedores sin historial, y ahí todos los modelos están cerca de 0.
- Es el resultado negativo que prevé el ADR-007. Con estos datos, una representación densa aprendida del historial no le gana a features explícitas de parecido, como la similitud de texto con todo el historial, la parte de ofertas en la entidad o en el departamento. Mi lectura es que el promedio de 50 vectores pierde lo que M2 ve directamente: si el proveedor ya le vendió a esa misma entidad o en esa misma provincia.
- Limitación: la pérdida de validación seguía bajando en la época 8, que era el tope fijado en el ADR-010. Con más épocas M3 mejoraría algo, pero en V estaba 42 % por debajo de M2, y es difícil que eso alcance para superarlo en 5 %.
- M3 diversifica más (novedad de 0.38 frente a 0.26) pero cubre menos candidatos (0.78 frente a 0.86).

## 5. Sensibilidad de consorcios (ADR-005)

Con la regla v2, lo que un proveedor hizo dentro de un consorcio cuenta en su historial con peso 0.5. Solo cambian las features de historial; las etiquetas siguen siendo v1. Se recalcularon las features (`data/gold/features_v2/`) y se reentrenó M2 con los mismos hiperparámetros.

| Corte | M2 con v2 | M2 con v1 | Diferencia [IC 95 %] | Relativa |
|---|---|---|---|---|
| C1 | 0.4787 | 0.4723 | +0.006 [+0.003, +0.010] | +1.3 % |
| C2 | 0.4595 | 0.4542 | +0.005 [+0.002, +0.009] | +1.2 % |
| C3 | 0.5637 | 0.5545 | +0.009 [+0.005, +0.013] | +1.7 % |
| C4 | 0.5183 | 0.5093 | +0.009 [+0.006, +0.013] | +1.8 % |
| C1–C4 | 0.5051 | 0.4976 | +0.007 [+0.006, +0.009] | +1.5 % |

- La v2 mejora poco pero de forma consistente: los 4 cortes tienen el intervalo por encima de 0.
- **El cambio grande está en los proveedores sin historial propio.** Pasan de 0.012 a 0.057, casi 5 veces. Algunos proveedores "nuevos" con la regla v1 ya habían participado en consorcios, y con la v2 ese historial cuenta. En el resto de segmentos el cambio es de 0 a 2.6 %.
- Ahí hay un límite: la lista de integrantes solo existe para consorcios que ganaron. Por eso la v2 solo puede repartir el 36 % de las ofertas de consorcios (ADR-005), y una fila v2 se conoce recién cuando se conoce la primera buena pro del consorcio.
- **Para el asesor:** el ADR-005 dejó la v1 como regla principal y la v2 como análisis de sensibilidad. Con este resultado propongo usar la v2 para las features (no para las etiquetas) en el modelo de la Fase 4. No lo cambié acá porque el modelo adoptado con el criterio pre-registrado es M2 con v1.

## 6. Reproducibilidad (H-07)

Después de hacer commit del código, volví a correr todo desde `1d62809` (`make oro texto features baselines m2 ablacion m3 sensibilidad reporte`, ~1.3 h):

- Los 3 406 valores de los cinco resúmenes (`baselines`, `m2`, `ablacion`, `m3`, `sensibilidad_v2`) salieron exactamente iguales a la primera corrida: métricas, intervalos, árboles elegidos y pérdidas de validación del M3.
- El texto (tf-idf, grupos y svd) salió idéntico byte a byte.
- Cinco de las seis tablas de oro salieron idénticas byte a byte. En `perfiles` cambió un solo valor: `adjudicado_365_soles` de 1 perfil de 60 818, por 1.5e-8 soles. Era la suma en double en paralelo de DuckDB, que no siempre suma en el mismo orden. No es una feature y no mueve la regla de 1 700 UIT, pero la corregí sumando en decimal (`ff62655`). Con ese cambio, dos reconstrucciones de oro dan las seis tablas iguales byte a byte, y las 432 features (v1 y v2) salen iguales byte a byte a las que usaron los modelos.

Cada experimento deja en `data/experimentos/<nombre>/registro.json` el commit, el oro y el texto que usó, los sha-256 del protocolo y de las reglas, los parámetros y el tiempo. Los registros dicen `git_cambios_sin_commit: true` porque mientras corría edité `docs/fase2/README.md`; el código era el del commit. Los archivos sin seguimiento (el pptx de la Fase 1 y el diagrama) se listan aparte en `git_sin_seguimiento`.

## Gate de salida

| Punto del informe | Estado |
|---|---|
| Reglas versionadas | Sí: `rules/v1.yaml` con fuente, vigencia, versión y `reason_code`; la misma versión al evaluar y al servir |
| Ninguna recomendación viola una regla dura | Sí: pruebas en `tests/elegibilidad/` sobre datos de juguete y sobre lo evaluado |
| LightGBM/LambdaRank | Sí: M2, con `query_id = (proveedor, lunes)` |
| Ablaciones | Sí: 9 familias × 4 cortes, con intervalo |
| Métricas de concentración | Sí: cobertura, Gini de ítems y entidades, top 1 %, diversidad y novedad |
| Supera al baseline según criterio predefinido en la mayoría de cortes | Sí: 4 de 4 cortes, +20 % de NDCG@10 sobre M1 |
| Sin degradación crítica de segmentos | Sí: mejora en todos los segmentos |
| Modelos avanzados solo con ablación/gate positivo (ADR-007) | Sí: M3 no pasa su criterio y no se adopta |

## Lo que queda como limitación o pendiente

- **Arranque en frío de proveedores.** Los proveedores sin historial (7 % de las consultas) quedan con NDCG@10 de 0.01 con M2 y de 0.003 con M1, apenas por encima del azar. Ningún modelo resuelve esto con los datos actuales, porque del proveedor nuevo no se sabe qué vende. En la Fase 4 propongo un onboarding opcional (rubros y región declarados) y medirlo en el piloto.
- **Frecuencia del `decision_time`.** Con un lunes por semana se pierde el 30 % de las ofertas (Fase 2, hallazgo 1). Hay que decidirlo con el asesor antes del piloto.
- **Métricas offline.** Miden si el proveedor ofertó a lo recomendado entre lo que ya hizo, no si la recomendación cambia su conducta. Eso solo se mide en el piloto, con el registro de exposición (H-10, Fase 4).
- Tampoco quedó para esta fase el SBOM, el escaneo de secretos y el análisis de dependencias (H-13). Van antes de exponer la API, en la Fase 4.

Los tres primeros se trabajaron después, en la Fase 3b (ADR-011): `docs/fase3b/README.md`.
