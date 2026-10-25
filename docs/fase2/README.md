# Fase 2: oro y evaluación

Fecha: 2026-10-25. Sigue la hoja de ruta del informe de auditoría (sección 12): tablas de oro, conjuntos de candidatos, backtesting rodante y baselines. El gate de salida es "un comando reproduce la evaluación sin leakage y documenta los sesgos residuales".

Antes de correr cualquier modelo dejé el protocolo escrito y guardado en git: `docs/adr/ADR-010-protocolo-evaluacion.md` (commit `505067a`). Ahí están los cortes, el embargo, cómo se eligen las consultas, las métricas y los criterios para adoptar cada modelo. **Hay que confirmarlo con el asesor.**

## Cómo correrlo

```
make oro         plata -> oro (~3 min)
make texto       tf-idf, grupos de rubro y svd (~1 min)
make features    features proveedor x ítem de cada lunes (~8 min)
make baselines   aleatorio, popularidad, M0 y M1 (~3 min)
make reporte     tablas de docs/fase2/resultados.md y docs/fase3/resultados.md
make test        pruebas rápidas (50 pruebas, ~75 s)
```

Todo junto: `make evaluacion` (también corre la Fase 3). Los resultados detallados están en `docs/fase2/resultados.md`, que se genera solo.

## Capas

```
data/gold/<tabla>.parquet                       6 tablas de oro
data/gold/texto/                                tf-idf, grupos de rubro y svd
data/gold/features/{evaluacion,entrenamiento}/  un parquet por lunes
data/gold/_corridas/<run_id>.json               registro de cada corrida de oro
data/experimentos/<experimento>/                métricas por consulta, resumen y registro de cada experimento
```

## 1. Tablas de oro

`pipelines/oro.py` arma las tablas de la sección 7.1 del informe para el Producto B. El contrato de cada una (grano, llave, fuentes, regla temporal, tipos y nulos) está en `contracts/gold/_gold.yml`. Pandera las valida con el mismo `pipelines/contratos.py` de plata, y DuckDB revisa que las llaves no se repitan.

| Tabla | Grano | Filas |
|---|---|---|
| candidatos | un ítem candidato en un lunes (2019–2026) | 1 017 885 |
| interacciones | un actor, un ítem y un nivel (postuló o ganó, solo o en consorcio) | 2 234 366 |
| items_versionados | una versión visible de una oportunidad (convocatoria o PAC) | 2 585 997 |
| consultas | una consulta (proveedor, lunes) de evaluación o de entrenamiento | 62 700 |
| elegibilidad | una regla de proveedor para la consulta de un lunes | 121 636 |
| perfiles | el perfil as-of de un proveedor en un lunes | 60 818 |

- **candidatos** sale de la macro `items_abiertos(t)` de la Fase 1, lunes por lunes. Guarda `candidate_source` solo para trazar.
- **interacciones** tiene las dos reglas de atribución del ADR-005. Las filas `v1` son lo que el proveedor hizo con su RUC: 1 382 760 ofertas y 423 773 buenas pro. Las filas `v2` reparten lo hecho en consorcio a sus integrantes, con peso 0.5: 216 285 ofertas y 211 548 buenas pro. Una fila `v2` se conoce recién cuando se conocen la oferta y la primera buena pro del consorcio, porque la lista de integrantes solo se publica para los consorcios que ganan.
- **items_versionados** pone las convocatorias y las líneas del PAC en una misma tabla con `source_type`, como pide el ADR-003. `estado_visible` es lo que se veía al publicar, no el resultado.
- **consultas** tiene 6 500 consultas de evaluación por corte (500 por lunes) y 30 200 de entrenamiento (200 por lunes, de 2023-03 a 2026-01). La muestra se elige por el menor `md5(actor_id || lunes)` entre los proveedores activos y elegibles, así que no depende de ningún modelo.
- **elegibilidad** evalúa las reglas de proveedor de `rules/v1.yaml`. 574 de las 485 682 consultas posibles (0.12 %) eran de proveedores impedidos ese lunes y no entraron.
- **perfiles** tiene los agregados as-of de cada proveedor muestreado: ofertas, buenas pro, rubros, entidades, departamento principal, montos y estado MYPE. La regla de las 1 700 UIT del ADR-002 marca el 5.8 % de los perfiles como `no_mype_por_ventas`; el 32 % está acreditado en el REMYPE y el 62 % queda sin información.

Las reglas as-of sobre tablas de oro (`interacciones_conocidas(t, regla)` y `candidatos_de(actor, t)`) están en `pipelines/asof_oro.sql`. Van en un archivo aparte porque DuckDB necesita que las tablas existan al crear la macro.

## 2. Protocolo (ADR-010)

- Consulta `(proveedor, lunes)`. Se ordena todo el conjunto de candidatos de ese lunes, sin muestrear negativos.
- Etiqueta: presentó oferta (regla v1). Es positive-unlabeled: no ofertar no significa que no le interesara. El horizonte de la etiqueta es la ventana del propio ítem: la oferta se presenta hasta el cierre, incluso si hubo prórroga. Ninguna oferta se presentó antes de un lunes en que su ítem era candidato.
- Un corte de validación (V, mar–may 2025) y cuatro de prueba (C1 jun–ago 2025, C2 sep–nov 2025, C3 dic 2025–feb 2026, C4 mar–may 2026), de 13 lunes cada uno.
- Embargo final desde el 2026-06-01, porque los procesos convocados después todavía no aparecían adjudicados en el snapshot.
- Para entrenar un corte que empieza en `c` se usan los lunes de `c − 104` a `c − 6` semanas, y solo ítems cerrados y ofertas conocidas hasta `c`.
- Todo lo que se elige (pesos de M1, hiperparámetros, el baseline B) se elige solo con V.

## 3. Texto y grupos de rubro

`ml/texto.py` ajusta todo con los 585 725 ítems visibles antes del 2025-03-03, el inicio del primer corte. Así ninguna corrida usa vocabulario sacado del futuro.

- TF-IDF de la descripción del ítem y el nombre CUBSO: 35 610 palabras.
- 300 grupos de rubro con k-means sobre el nombre CUBSO. Hacen falta porque el código CUBSO de los datos es plano, de 8 dígitos, sin la jerarquía de segmento y familia. Hay ~34 mil códigos y el 41 % aparece una sola vez. Los grupos salen razonables: combustibles, alquiler de maquinaria, mantenimiento o medicamentos quedan cada uno en su grupo. El más grande (56 mil ítems) mezcla obras, que igual están fuera del alcance.
- SVD de 64 dimensiones para la torre del ítem del M3.

## 4. Features

`ml/features.py` arma, para cada lunes, cada consulta contra todos sus candidatos (evaluación) o contra sus positivos más 100 candidatos al azar (entrenamiento). Son 70.8 millones de pares en 680 MB y tardan 8 minutos.

Hay 44 features en 9 familias, la misma división que usa la ablación de la Fase 3:

- actividad (11)
- rubro (7)
- entidad (4)
- geografía (4)
- monto (4)
- texto (1, similitud con el perfil de texto del proveedor)
- ítem (8)
- MYPE (3)
- popularidad (2)

Lo del proveedor sale de `interacciones_conocidas(t, regla)` y del perfil as-of. No se usan `candidate_source`, `estado_item`, `fuentes` ni `proveedores_registro`.

## 5. Resultados de las referencias, M0 y M1

NDCG@10 (detalle e intervalos en `resultados.md`):

| Modelo | V | C1 | C2 | C3 | C4 | C1–C4 |
|---|---|---|---|---|---|---|
| aleatorio | 0.0023 | 0.0037 | 0.0028 | 0.0034 | 0.0020 | 0.0030 |
| popularidad global | 0.0027 | 0.0030 | 0.0019 | 0.0036 | 0.0018 | 0.0026 |
| M0: popularidad segmentada | 0.0061 | 0.0037 | 0.0034 | 0.0050 | 0.0027 | 0.0037 |
| M1: contenido | 0.4221 | 0.3979 | 0.3796 | 0.4667 | 0.4147 | 0.4147 |

- **La popularidad no sirve de piso.** La global queda igual que el azar, y M0 le gana al azar en V pero no en C1–C4: +0.0007, con un intervalo de [−0.0001, +0.0016]. Además recomienda casi lo mismo a todos: el top-10 cubre el 5.5 % de los candidatos, con un Gini de 0.98. Los proveedores son muy especialistas, así que lo que es popular en general no es lo que busca cada uno.
- **M1 explica casi toda la señal.** En C1–C4 tiene NDCG@10 de 0.41, recall@10 de 0.55 y hitrate@10 de 0.63: en 6 de cada 10 consultas al menos una de las ofertas reales está en su top-10. Cubre el 83 % de los candidatos.
- **Para los proveedores sin historial, nada funciona.** Son el 7 % de las consultas. M1 tiene ahí 0.0031, igual que el azar, porque sin historial solo le queda la popularidad. Con los datos actuales no hay nada del proveedor nuevo que diga qué vende.
- Los pesos de M1 que salieron de la grilla de V (texto 2, historial 0.5, geografía 0.5, popularidad 0.1) quedaron en el borde de la grilla. Más peso al texto probablemente ayudaría, pero no amplié la grilla después de verla. M2 aprende esos pesos solo.
- B, el baseline de la Fase 3, es M1.

## 6. Pruebas

- `tests/unit/test_metricas.py`: NDCG, precision, recall, MAP, empates, Gini y bootstrap sobre casos calculados a mano.
- `tests/temporal/test_oro.py`:
  - Los cortes y el embargo coinciden con el protocolo.
  - Los candidatos de 25 lunes al azar son exactamente `items_abiertos(t)`.
  - La muestra de un lunes se puede recalcular desde plata y sale igual.
  - El perfil de un lunes no cambia si se borra todo lo que se conoce después.
  - Las interacciones v2 se conocen después de la oferta.
  - El entrenamiento de un corte solo usa lo conocido en el corte.
  - **Las 44 features de un lunes salen idénticas si se borran todas las interacciones posteriores a ese lunes** (H-03).
- `tests/elegibilidad/test_reglas.py`: ver la Fase 3.

## Gate de salida

| Punto del informe | Estado |
|---|---|
| Gold tables | Sí: 6 tablas con contrato, validadas con Pandera y llaves únicas |
| Candidate sets | Sí: `candidatos`, igual a `items_abiertos(t)` en cada lunes |
| Backtesting rodante | Sí: V + 4 cortes de 13 lunes que recorren un año fiscal, con embargo |
| Baselines | Sí: aleatorio, popularidad global, M0 y M1, con intervalos por proveedor |
| Un comando reproduce la evaluación sin leakage | Sí: `make evaluacion`; las pruebas temporales muestran que ninguna feature, perfil ni candidato cambia si se borra el futuro |
| Sesgos residuales documentados | Sí: ver abajo y el ADR-010 |

## Hallazgos nuevos

1. **Con un lunes por semana se pierde cerca del 30 % de las ofertas.** El 22.9 % de los ítems de bienes y servicios de 2023–2026 tiene una ventana más corta que una semana y nunca está abierto un lunes. En esos ítems cae el 29.5 % de las ofertas. Con dos decisiones por semana (lunes y jueves) se cubriría el 78 % de las ofertas, y con una diaria el 95.5 %. **Para el asesor:** esto cambiaría el ADR-004. El costo es que evaluar sale entre 2 y 7 veces más caro.
2. **La popularidad no es un piso útil en este dominio** (sección 5).
3. **El arranque en frío de proveedores sigue sin resolverse** (sección 5). Para la Fase 4 propongo pedir al proveedor nuevo sus rubros y su región al registrarse (onboarding), como sugiere el informe en sus riesgos residuales.
4. **En 2025 hay menos candidatos.** La mediana trimestral de candidatos por lunes fue de 1 300–2 300 en 2025, frente a 1 800–3 400 en 2023–2024, sobre todo en el primer semestre. Puede ser por el cambio a la Ley 32069 (vigente desde abril de 2025, por confirmar). El corte V cae justo en esa transición, pero las métricas de V y C1–C4 no muestran un quiebre fuerte.

## Sesgos residuales y limitaciones

- Lo cancelado y lo que seguía en marcha al corte no está en ninguna fuente (H-12). Los candidatos de entrenamiento "saben" que no se cancelaron.
- Las consultas evaluadas son solo de proveedores que ofertaron algo esa semana: la métrica mide "entre lo que sí hizo, ¿qué tan arriba quedó?", no si el proveedor habría ofertado más con la recomendación.
- La etiqueta es positive-unlabeled. NDCG penaliza recomendar algo útil que el proveedor no vio.
- Las sanciones anuladas por el Tribunal no aparecen (ADR-006).
- El 1.4 % de las ofertas es de ítems que no están en plata (Fase 1) y no cuentan.
- La exposición (`gold_exposure_log`) recién existe cuando haya un servicio (Fase 4).
- Los segmentos son del proveedor (historial, MYPE, región, actividad). El informe también sugiere segmentar por rubro. No lo agregué porque no estaba en el ADR-010; se puede hacer como análisis aparte, sin cambiar la decisión.
- El valor de la UIT de 2026 (S/ 5 500) está en `pipelines/protocolo.py`. Conviene confirmarlo con el decreto del MEF, aunque un error pequeño casi no cambia la regla de 1 700 UIT.
