# ADR-010: Protocolo de evaluación temporal y criterios de promoción

Estado: propuesto (2026-10-25), pendiente de confirmar con el asesor. Se escribió y se guardó en git antes de correr cualquier modelo, para que los cortes, las métricas y los criterios no se ajusten después de ver resultados.

## Contexto

El ADR-004 fija el `decision_time` (cada lunes), los candidatos (`items_abiertos(t)`) y la etiqueta (presentó oferta), y deja para la Fase 2 el embargo. El ADR-007 fija la escalera M0 → M3 y el criterio de M3. Falta decir cómo se cortan los datos, qué consultas se evalúan, cómo se entrena sin mirar el futuro y qué tiene que pasar para que un modelo se adopte (H-04, gate de las fases 2 y 3).

Lo medido antes de escribir este ADR (lunes de 2022 a 2026):

- Por lunes hay entre 1 300 y 3 400 candidatos de bienes y servicios, y entre 1 800 y 3 900 proveedores con al menos una oferta a esos candidatos.
- Cerca del 8 % de esos proveedores no tiene ninguna oferta conocida antes del lunes (sin historial).
- Ninguna oferta se presentó antes de un lunes en que su ítem era candidato.
- Los candidatos que vienen de convocatorias se mantienen hasta mayo de 2026, bajan en junio y desde el 17/08/2026 no queda ninguno (hallazgo 1 de la Fase 1).
- El 22.9 % de los ítems de bienes y servicios de 2023–2026 nunca está abierto un lunes (su ventana es más corta que una semana), y ahí cae el 29.5 % de las ofertas. Con un `decision_time` semanal esos ítems no se recomiendan nunca. Se declara como limitación y se le propone al asesor revisar la frecuencia (ver Consecuencias).

## Decisión

### Consultas y etiquetas

- Consulta: `query_id = (actor_id, lunes t)`, solo proveedores con RUC válido (ADR-002).
- Candidatos de la consulta: `items_abiertos(t)` menos lo que prohíben las reglas duras de `rules/v1.yaml` para ese proveedor (ADR-006). Al evaluar se ordena el conjunto completo, sin muestrear negativos.
- Etiqueta: 1 si el proveedor presentó oferta al ítem (ofertas, regla de atribución v1 del ADR-005), 0 si no. "Ganó" se reporta aparte como métrica secundaria. Un 0 no significa que el ítem no le interesara (positive-unlabeled).
- Se evalúan las consultas con al menos una etiqueta 1 (sin eso NDCG no está definido). Por lunes se toman hasta 500 proveedores activos, elegidos por el menor `md5(actor_id || lunes)`. Es determinista y no depende del modelo.

### Cortes

Un corte de validación y cuatro de prueba, de 13 lunes cada uno. Juntos recorren un año fiscal completo:

| Corte | Lunes evaluados | Uso |
|---|---|---|
| V | 2025-03-03 a 2025-05-26 | elegir pesos e hiperparámetros |
| C1 | 2025-06-02 a 2025-08-25 | prueba |
| C2 | 2025-09-01 a 2025-11-24 | prueba |
| C3 | 2025-12-01 a 2026-02-23 | prueba |
| C4 | 2026-03-02 a 2026-05-25 | prueba |

- Embargo final: no se evalúa ningún lunes desde el 2026-06-01. Es el embargo que pedía el ADR-004: unos 4 meses antes del corte del snapshot (2026-09-30), porque los procesos convocados en ese periodo todavía no aparecían adjudicados.
- Los pesos de M1 y los hiperparámetros de M2 y M3 se eligen solo con V y quedan fijos para C1–C4. No se vuelven a tocar después de ver C1–C4.

### Entrenamiento sin mirar el futuro

Para un corte que empieza el lunes `c`:

- Lunes de entrenamiento: de `c − 104 semanas` a `c − 6 semanas`.
- Solo se usan ítems con `abierto_hasta + 1 <= c` y ofertas con `conocida_desde <= c`: lo que ya se sabía en `c`.
- Por lunes de entrenamiento se toman hasta 200 proveedores activos (menor `md5(actor_id || lunes || 'e')`), con todas sus etiquetas 1 y 100 candidatos más elegidos al azar de forma determinista.
- Las features de cualquier consulta (entrenamiento o prueba) se calculan as-of su propio lunes con las macros de `pipelines/asof.sql`. En un lunes de prueba se usa lo que ya se conocía ese lunes; el modelo queda congelado en `c`.
- El vocabulario de texto (TF-IDF) y los grupos de rubro se ajustan una sola vez con ítems visibles antes del 2025-03-03, el inicio del primer corte. Así no usan nada posterior a ningún corte.

### Métricas

- Principal: NDCG@10 con etiqueta binaria.
- Secundarias: Precision@10, Recall@10, HitRate@10, MAP@10, NDCG@10 con ganancia 2 si ganó, y las mismas a 5 y 20.
- Concentración y cobertura (H-10), sobre todas las listas top-10 de un corte: cobertura de candidatos, Gini de la exposición por ítem y por entidad, diversidad dentro de la lista (grupos de rubro distintos en el top-10) y novedad (parte del top-10 en grupos donde el proveedor nunca postuló).
- Incertidumbre: bootstrap por proveedor (1 000 repeticiones, se remuestrean proveedores con todas sus consultas). La diferencia entre dos modelos se calcula pareada por consulta.
- Segmentos: con y sin historial, MYPE acreditada y sin información (as-of), región del proveedor (Lima y Callao frente al resto, según su departamento principal as-of) y nivel de actividad (1–4, 5–49 y 50 o más ofertas previas).

### Modelos

- Referencias que no son niveles de la escalera: orden aleatorio y popularidad global (ofertas del último año en el grupo de rubro del ítem, igual para todos).
- M0: popularidad segmentada y recencia. El segmento es el departamento principal del proveedor as-of `t`, o "nacional" si no tiene historial. El puntaje es la cantidad de ofertas del último año, hechas por proveedores de su segmento, a ítems del mismo grupo de rubro. Los empates se rompen por recencia: primero lo publicado más recientemente.
- M1: contenido con pesos fijos. Suma la similitud de texto (TF-IDF) entre el ítem y el perfil del proveedor, la coincidencia de rubro, grupo de rubro y entidad, la parte de sus ofertas en el departamento del ítem, si el monto cae en su rango histórico, y el puntaje de M0. Los pesos se eligen en V con una grilla de 36 combinaciones.
- M2: LightGBM con LambdaRank sobre unas 40 features proveedor × ítem, agrupadas en 9 familias: actividad, rubro, entidad, geografía, monto, texto, ítem, MYPE y popularidad. La grilla de V tiene `num_leaves` en {31, 63} y `min_data_in_leaf` en {50, 200}, con early stopping en los últimos 6 lunes de entrenamiento de cada corte.
- M3: modelo de dos torres (two-tower) en PyTorch.
  - Torre del ítem: texto reducido con SVD, grupo de rubro, entidad, departamento, familia del proceso y monto.
  - Torre del proveedor: promedio de la torre del ítem sobre sus últimas 50 ofertas conocidas en `t`, más su perfil.
  - El puntaje es el producto punto y se entrena con softmax sobre los candidatos de cada consulta.
  - Se evalúa solo, sin mezclarlo con M2. LightFM no se usa porque en PyPI solo está como código fuente (1.17, sin wheel) y en Windows habría que compilarlo; PyTorch ya está instalado.
- No se usan como features `candidate_source`, `estado_item`, `fuentes` ni `proveedores_registro`, porque salen del resultado de los procesos (Fase 1).

### Criterios de promoción

Sea B el mejor de M0 y M1 en el corte V. Se decide con V y no se cambia después.

- **M2 se adopta (gate de la Fase 3)** si se cumplen las dos condiciones:
  - En al menos 3 de los 4 cortes C1–C4, el NDCG@10 de M2 es mayor que el de B y el intervalo de confianza del 95 % de la diferencia no incluye 0.
  - En ningún segmento el NDCG@10 de M2, sumando los 4 cortes, es más de 5 % relativo menor que el de B.
- **M3 se adopta** con el criterio del ADR-007:
  - Mejora el NDCG@10 de M2 en al menos 5 % relativo en al menos 3 de los 4 cortes.
  - El intervalo de confianza del 95 % de la diferencia, sumando los 4 cortes, no incluye 0.
  - No empeora más de 5 % relativo en los proveedores sin historial.
- Si un modelo no pasa su criterio, se reporta como resultado negativo y se queda el anterior.
- Ablación (H-03): con los hiperparámetros elegidos, M2 se reentrena sin cada familia de features, y se reporta la pérdida de NDCG@10 en C1–C4 con su intervalo.

## Consecuencias

- Todo se reproduce con `make oro features modelos`. Cada corrida deja un registro en `data/experimentos/` con el commit, los hashes de plata y oro, los parámetros y las métricas (H-07).
- Se evalúan 52 lunes de prueba, con hasta 26 000 consultas, cada una ordenando todo su conjunto de candidatos.
- Sesgos residuales que se declaran:
  - Lo cancelado y lo que seguía en marcha no está en ninguna fuente (H-12).
  - Las sanciones anuladas no aparecen (ADR-006).
  - La etiqueta es positive-unlabeled.
  - Las consultas evaluadas son solo de proveedores que postularon algo esa semana.
  - Con un lunes por semana se pierde cerca del 30 % de las ofertas, las que caen en ventanas cortas. Para el asesor: revisar si el `decision_time` debería ser diario o dos veces por semana. Eso cambiaría el ADR-004.
- El primer año de cada ventana de entrenamiento coincide con la Ley 30225 y parte de la prueba con la Ley 32069 (vigente desde abril de 2025). Si el cambio de régimen afecta, se verá como diferencias entre cortes.
