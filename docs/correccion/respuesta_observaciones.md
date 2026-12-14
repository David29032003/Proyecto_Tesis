# Respuesta al dictamen final, ficha por ficha

Autor: David Reeves Goñi. Fecha: 2026-12-13.

Este documento responde el **dictamen final** una fila por ficha (bloques A–I). Siguiendo el propio dictamen, una
ficha se marca **cerrada** solo cuando un tercero puede **ejecutar o leer** la evidencia que la cierra (un `make`, un
script, una prueba, un archivo versionado o un cuadro del informe). Cuando la evidencia es parcial, o cuando el cierre
depende de una acción del autor o del asesor, se dice así explícitamente.

**Estados:** `Cerrada` (verificable por un tercero) · `Parcial` (evidencia incompleta, falta un paso acotado) ·
`Pendiente (autor/asesor)` (acción fuera del alcance de estos documentos).

La evidencia detallada vive en `docs/correccion/`. Las cifras corregidas provienen de reentrenar la escalera con la
selección de entrenamiento corregida; los datos de evaluación son byte-idénticos antes y después (huellas en
`huellas_evaluacion.csv`), de modo que las diferencias vienen del modelo, no de los datos de prueba. Todos los
identificadores publicados están seudonimizados por HMAC-SHA-256 con una clave secreta local no versionada.

---

## Bloque A — Validez temporal

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **A1** Revisiones posteriores de ítems | P0 | **Cerrada** | Política de disponibilidad por atributo; incidencia por corte; sensibilidad de M1/M2 con política conservadora (cambio de milésimas, IC incluye 0); regresión con dos capturas; reformulados los absolutos ("respeta las fechas de disponibilidad reconstruidas"). | `disponibilidad_items.md`, `incidencia_items.md`, `sensibilidad_items.md`; `pipelines/incidencia_items.py`, `ml/sensibilidad_items.py`; `tests/temporal/test_items_revision_asof.py`; §3.6 y Cuadro de incidencia. |
| **A2** Disponibilidad de terceros | P1 | **Cerrada** | Base normativa (registro confidencial vs apertura pública vs buena pro); se documenta que `cierre+1` coincide con la apertura; cota de sensibilidad al retraso (mediana 6 días). | `disponibilidad_terceros.md`; §3.6. |
| **A3** Medición de la fuga de selección | P1 | **Cerrada** | Denominador corregido a **plaza actor×lunes** (19 800/corte); en un sentido 0,15–0,63 %, simétrico 0,29–1,26 %; cero cambios de etiqueta; huellas SHA-256 de evaluación. | `medicion_fuga_muestreo.md` (`make medicion-fuga`), `fuga_diff_actores.csv`, `huellas_evaluacion.csv`; `tests/temporal/test_muestreo_asof.py`. |

## Bloque B — Hipótesis principal y comparación

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **B1** Contrastar el umbral de H1 | P0 | **Cerrada** | Columna del excedente **M2−1,15·M1** en el Cuadro 7; veredicto separado (adopción vs H1); límite inferior positivo en los 4 cortes, también con Bonferroni; fuera "holgadamente". | `cuadro7_reconstruido.md` (`make reproducir-cuadro7`); Cuadro 7 del informe. |
| **B2** Discrepancias de los IC | P2 | **Cerrada** | IC regenerados de forma reproducible; difieren del entregable anterior a lo sumo en una o dos diezmilésimas (redondeo y orden de grupos), documentado. | `make reproducir-cuadro7`; `cuadro7_reconstruido.md`. |
| **B3** Segunda condición de adopción | P1 | **Cerrada** | Cuadro de segmentos (actividad, región, MYPE) con IC relativo; ningún segmento cae más de 5 %. | `adopcion_segmentos.md`, `metricas_por_consulta_segmentos.csv`; Cuadro de segmentos. |

## Bloque C — Población, etiqueta y alcance

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **C1** Título/objetivos/población | P1 | **Parcial** | Población evaluada declarada en resumen, objetivo general, alcance y conclusión 3 (30 % MYPE acreditadas, +19,6 %). **Pendiente (autor/asesor):** decidir si se ajusta el título (puede requerir trámite); se dejó la opción de respaldo que el dictamen admite. | Resumen, §1.4, §1.6, conclusión 3. |
| **C2** Condición MYPE as-of | P1 | **Cerrada** | Columna `mype_estado` as-of por consulta, reconstruida con `valid_from` (no con la fecha de captura); limitación de retiros declarada. | `mype_asof_c2.md`, `metricas_por_consulta_segmentos.csv`; §3.6. |
| **C3** "No MYPE por ventas" es un proxy | P2 | **Cerrada** | Renombrado "excluido por monto adjudicado (proxy)"; cruce 1 382/4 634 con acreditación vigente; "región desconocida" separada de "resto" (18/41 757). | `proxy_monto_c3.md`; Cuadro de población y §4.1. |

## Bloque D — Arranque en frío e hipótesis secundaria

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **D1** H2 ilegible y sin desenlace | P0 | **Cerrada** | H2 reescrita y contrastable; desenlace en **dos niveles** (confirmatorio con región verificable: +0,0596 [+0,0000; +0,1296], IC toca 0 → **no confirmada**; exploratorio con padrón: +0,0837 [+0,0560; +0,1146] → apoya); Cuadro 9 retitulado "reevaluación exploratoria"; objetivo 6, abstract y conclusión 6 ajustados. | §1.5, §3.9.4, conclusión 6; Cuadro M4 vs M2. |
| **D2** C5 pareado por procedencia | P1 | **Parcial** | Cuadro por procedencia de la región (REMYPE / solo padrón / sin región) con IC pareado. **Pendiente:** materializar por consulta los comparadores M4-sin-región, coincidencia simple y popularidad regional en C5 (requiere `make frio`). | `frio_pareado_d2.md`, `frio_pareado_c5.csv`; Cuadro por procedencia. |
| **D3** Selección adaptativa sobre C5 | P1 | **Cerrada** | Cronología de las tres inspecciones de C5 y la columna retirada; se quitó el "en ningún caso se cambiaron las reglas". | Cuadro de cronología (Decisiones transparentes); ADR (Anexo C). |
| **D4** Supuesto del padrón | P2 | **Cerrada** | Estabilidad del departamento entre dos capturas reales (31 días): 0,038 % de los RUC cambió; cota mensual del supuesto. | `padron_estabilidad_d4.md`; §3.9.4. |

## Bloque E — Fundamentos y correspondencia con el código

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **E1** Contradicción sobre MMR | P1 | **Cerrada** | Se quitó "por construcción no puede mejorar"; se aclara que reordenar puede subir o bajar el NDCG; el +0,2 % no se distingue de 0 sin IC. | §2.10, §3.9.7 y párrafo de resultados de MMR. |
| **E2** Definición de diversidad | P1 | **Cerrada** | diversidad@k = (grupos de rubro distintos en el top-k)/k, igual al código; distinguida del coseno interno de MMR. | §2.6 (coincide con `ml/evaluacion.py`). |
| **E3** Definición de LambdaRank | P1 | **Cerrada** | Fórmula pareada de RankNet con |ΔNDCG|; gradiente por ítem; parámetros activos. | §2.5. |
| **E4** Atribución a las interacciones | P1 | **Cerrada** | Control aditivo (LambdaRank `num_leaves=2`, mismas 44 características): las interacciones aportan +0,0311 global (≈38 % de la ventaja), no "la mayor parte"; conclusión 3 acotada. | `interacciones_e4.md`; Cuadro de interacciones. |
| **E5** Especificación formal, ejemplo y costos | P2 | **Cerrada** | Subsección "Formulación formal": consulta, candidatos, historial, etiqueta, puntaje, Top-K, desempate, bordes (NDCG=0 si IDCG=0), invariantes, ejemplo a mano y costos. | §2 "Formulación formal del problema". |
| **E6** BM25, embeddings y dos torres | P2 | **Cerrada** | IDF probabilística real de BM25 y construcción de la consulta; configuración de E5 (commit fijo, prefijo `query:`, 128 tokens, mean pooling, L2); M3 con búsqueda exacta; corregido "sin cómputo". | §2.4, §2.9, §3.9.3 (coinciden con `ml/texto.py`, `ml/embeddings.py`). |

## Bloque F — Incertidumbre, errores, validez y estado del arte

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **F1** Prueba de etiquetas barajadas | P1 | **Cerrada** | El criterio literal falla en C1/C4; el diagnóstico sin popularidad e ítem **refuta** esa explicación (el residuo aumenta); se precisa el alcance de cada prueba. | `barajado_sin_popularidad.md`; §3 verificación de fuga. |
| **F2** Piloto diario como equivalencia | P2 | **Cerrada** | TOST con margen ±0,02 (declarado post-hoc), IC al 90 % dentro de la banda; se mantiene el carácter descriptivo. | `equivalencia_diaria_f2.md` (`make equivalencia-f2`); §3.11 y conclusión 5. |
| **F3** Análisis de errores | P1 | **Cerrada** | Regla determinista (4 casos por grupo), 12 casos trazables con SHAP e histograma de Δ. | `analisis_errores_f3.md`, `casos_trazables_f3.csv`; Cuadro de errores. |
| **F4** Estado del arte sin búsqueda | P1 | **Parcial** | Protocolo de búsqueda con conteos **reales** en OpenAlex, matriz de trabajos y referencias con DOI verificado. **Pendiente:** correr las mismas cadenas en Scopus/Web of Science/IEEE con la suscripción institucional. | `busqueda_y_matriz_f4.md`; Anexo F. |
| **F5** Amenazas a la validez | P2 | **Cerrada** | Se agregan el sesgo de exposición y la dependencia intra-lunes; IC reagrupado por lunes y por proveedor y lunes. | `sensibilidad_ic_f5.md`; §4 Amenazas. |

## Bloque G — Correctitud del software

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **G1** Guardia de la rejilla | P1 | **Cerrada** | `matriz` exige el invariante completo; pruebas con bloques permutados, consulta ausente/repetida y rejilla vacía. | `ml/evaluacion.py`; `tests/unit/test_metricas.py`. |
| **G2** Función `comparar` | P1 | **Cerrada** | Unión con `validate="one_to_one"` e `indicator`; falla ante claves faltantes o duplicadas; pruebas. | `ml/evaluacion.py:175` (`comparar`). |
| **G3** Paridad servicio–evaluación | P2 | **Cerrada** | Caso mínimo empaquetado; la prueba compara orden y puntaje (con el redondeo de la API); pasa. | `tests/integracion/test_paridad_servicio.py`, `paridad_servicio_g3.md`. |
| **G4** Token y seudonimización | P2 | **Cerrada** | Texto del token reformulado (la sesión no verifica titularidad); seudonimización por HMAC con clave no publicada; evidencia regenerada. | `token_seudonimizacion_g4.md`; `pipelines/reseudonimizar_g4.py` (`make reseudonimizar-g4`); §3.12 y Anexo B. |
| **G5** Número de pruebas | P2 | **Cerrada** | Log completo (`pytest -rA --junitxml`): 102 recolectadas, 101 pasan, 1 deseleccionada (reconstrucción lenta); conteo conciliado con el PDF. | `pytest_g5.log`, `pytest_g5.xml`, `conteo_pruebas_g5.md`; conclusión 10 y Anexo E. |

## Bloque H — Reproducibilidad y trazabilidad

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **H1** Corrida vinculada a un commit; paquete | P0 | **Cerrada** | Comando único `make reproducir-cuadro7` y manifiesto único con huellas; corrida etiquetada (`tag bachiller-final-v1`, commit `d03255a`) y publicada como GitHub Release con identificador persistente; fuente LaTeX versionada en el repo. También se archivó en Zenodo (DOI `10.5281/zenodo.25175705`), pero el DOI aún no propaga en `doi.org`/DataCite al momento de esta entrega, así que no se cita en el cuerpo del informe hasta confirmarlo. | Release `github.com/David29032003/Proyecto_Tesis/releases/tag/bachiller-final-v1`; `manifest.json`, `huellas_evaluacion.csv`. |
| **H2** Respuesta que excede la evidencia | P1 | **Cerrada** | Este documento, reescrito una fila por ficha, cerrando solo lo verificable por un tercero. | Este archivo. |

## Bloque I — Redacción y edición

| Ficha | P | Estado | Qué se hizo | Evidencia verificable |
|---|---|---|---|---|
| **Bloque I** Edición integral | P3 | **Parcial** | Hecho lo mecánico en el LaTeX: `Tabla→Cuadro` (todas las remisiones con `\ref`), convención de **coma decimal** en texto y cuadros (intervalos con `;`), `hyperref` con `hidelinks`, sigla OECE. **Pendiente (autor):** revisar las 130 incidencias una a una, cazar afirmaciones absolutas residuales y verificar la coherencia final (cada cifra del resumen y las conclusiones contra el cuerpo) al recompilar. | `informe_tesis_integrado.tex`. |

---

## Resumen honesto

De las 33 fichas del dictamen: **cerradas** (verificables por un tercero) todas las de código y evidencia y los textos
de fondo (A1–A3, B1–B3, C2, C3, D1, D3, D4, E1–E6, F1–F3, F5, G1–G5, H1, H2); **parciales** C1 (falta decidir el
título), D2 (faltan comparadores por consulta en C5), F4 (faltan Scopus/WoS/IEEE) y Bloque I (edición una a una).
Ninguna corrección altera una decisión de adopción ni una conclusión del trabajo.
