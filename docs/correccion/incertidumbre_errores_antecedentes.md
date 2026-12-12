# Punto 6 del dictamen: incertidumbre, errores reales y antecedentes

Fecha: 2026-12-05. Cubre el desenlace de la prueba de permutación (reexaminada con la selección ya corregida), la
incertidumbre de la diferencia del piloto diario, un análisis de errores reales reproducible, la comparación
crítica de los antecedentes más cercanos, y la verificación de atribuciones y cifras.

## 1. Prueba de permutación: criterio, desenlace y qué detecta cada prueba

Son tres pruebas distintas (`ml/permutacion.py`), y conviene decir qué fuga detecta cada una:

- **Etiquetas barajadas.** Se baraja la etiqueta dentro de cada consulta de entrenamiento y se reentrena. Detecta
  una fuga *por consulta*: si alguna feature trajera la respuesta dentro de la consulta, el modelo barajado
  seguiría rindiendo. **Desenlace (corregido):** el modelo barajado colapsa a NDCG@10 = 0.0057 en C1–C4, el ~1.1 %
  del valor real (0.4973). No hay fuga de ese tipo.
- **Una feature sola.** Se ordena solo por cada feature. Detecta un atajo trivial (una columna que resuelve la
  tarea). Solo `x_texto_cos` pasa el umbral de revisión de 0.30 (≈0.33), y es señal legítima (similitud de texto
  as-of t), no una copia de la etiqueta.
- **Permutación por familia.** Detecta qué familias llevan señal y si la importancia por permutación coincide con
  la de la ablación (coinciden, Spearman ≈ 0.93).

**El criterio literal y su desenlace.** El criterio pre-registrado pedía que el modelo barajado quedara dentro del
intervalo del *aleatorio puro* en los cuatro cortes; falla en C3 y C4 por márgenes de milésimas. La comparación
que informa es contra **M0** (popularidad), no contra el azar: ahí el barajado da +0.0020 [+0.0010, +0.0029]. Es
una diferencia de 0.002 de NDCG@10 —el barajado queda una pizca por encima de M0—, atribuible a que, aun con las
etiquetas barajadas, el modelo todavía capta la popularidad marginal de los ítems (ítems más ofertados en
general), que es casi lo que mide M0. No es fuga de la etiqueta.

**Sobre el confound que señala el dictamen.** El dictamen observa, con razón, que "una pérdida de señal al barajar
es compatible con una selección previa contaminada": la prueba de permutación de la versión original se corrió con
la muestra que tenía la fuga de selección (punto 1). Esta reejecución usa la **muestra ya corregida** (entrenamiento
as-of el corte), y el modelo barajado igual colapsa (0.0057 ≈ M0). Es decir, la conclusión de "no hay fuga de
etiqueta" **no dependía** de la fuga de selección: se sostiene después de corregirla.

## 2. Piloto diario: la incertidumbre de la diferencia (no la superposición de intervalos)

El manuscrito mostraba 0.4729 (lunes) y 0.4775 (otras fechas) con intervalos que se superponen, y concluía que no
hay diferencia. El dictamen señala, con razón, que **superponer intervalos individuales no contrasta
equivalencia**. Se calcula la incertidumbre de la **diferencia**, con bootstrap por proveedor:

> otras fechas − lunes = **+0.0045 [−0.0061, +0.0160]** (NDCG@10, C1, bootstrap por proveedor).

Lectura honesta: la diferencia **no se distingue de 0**, pero el intervalo llega hasta ±0.016, así que con estos
datos **tampoco se puede afirmar equivalencia** dentro de un margen estrecho (p. ej. ±0.01). Por eso el resultado
se presenta como **descriptivo**: no hay evidencia de que la calidad cambie según el día, y lo que la frecuencia
semanal pierde es **cobertura** (67.2 % de las ofertas con un lunes, 82.2 % con tres fechas), no, hasta donde se
puede medir, calidad. No se afirma equivalencia formal.

## 3. Análisis de errores reales (selección reproducible)

Regla determinista: sobre las consultas de C1–C4, se ordena por `diff = NDCG@10(M2) − NDCG@10(M1)` y se toman las 4
de mayor diferencia (M2 mejora), las 4 de menor (M2 empeora) y 4 con `|diff| < 0.01` y M2 > 0 (empatan),
desempatando por `(actor, lunes)`. Para cada una se re-rankeó la consulta con M1 y M2 y se ubicó la posición de la
oferta observada.

| Grupo | Corte | Fecha | Hist. | Cand. | Pos. oferta M1 | Pos. oferta M2 | NDCG M1 → M2 |
|---|---|---|---|---|---|---|---|
| M2 mejora | C4 | 2026-05-04 | sí | 2626 | 20 | 1 | 0.00 → 1.00 |
| M2 mejora | C1 | 2025-07-07 | sí | 2087 | 13 | 1 | 0.00 → 1.00 |
| M2 mejora | C3 | 2026-02-23 | sí | 1223 | 16 | 1 | 0.00 → 1.00 |
| M2 mejora | C2 | 2025-09-15 | sí | 2193 | 34 | 1 | 0.00 → 1.00 |
| M2 empeora | C4 | 2026-04-20 | sí | 2348 | 1 | 12 | 1.00 → 0.00 |
| M2 empeora | C4 | 2026-05-11 | **no** | 2436 | 1 | 350 | 1.00 → 0.00 |
| M2 empeora | C2 | 2025-09-08 | sí | 2381 | 1 | 20 | 1.00 → 0.00 |
| M2 empeora | C4 | 2026-03-02 | sí | 1608 | 1 | 15 | 1.00 → 0.00 |
| Empatan | C4 | 2026-04-27 | sí | 2507 | 1 | 1 | 1.00 → 1.00 |
| Empatan | C1 | 2025-08-11 | sí | 2268 | 1 | 1 | 1.00 → 1.00 |

Lecturas:

- **Cuando M2 mejora**, sube la oferta observada de posiciones 13–34 a la 1: su combinación aprendida rescata ítems
  que los pesos fijos de M1 enterraban.
- **Cuando M2 empeora**, M1 tenía la oferta en la posición 1 y M2 la bajó. El caso más extremo (2026-05-11, pos.
  350) es un **proveedor sin historial**: M2 no tiene señal para él y lo ordena casi al azar; es exactamente el
  caso que atiende M4 (el enrutador manda esas consultas a M4, no a M2). Los otros son proveedores con historial
  donde M2 reordena peor en esa consulta puntual, aunque en agregado gane.
- **Falsos aciertos aparentes:** un NDCG de 1.00 con una sola oferta observada significa "puso arriba el único ítem
  que sabemos que ofertó", no que acertó todo lo relevante (etiqueta PU, punto 3). Por eso el análisis de errores
  se lee junto con la limitación de la etiqueta incompleta.

## 4. Antecedentes: comparación crítica explícita

| Dimensión | García Rodríguez et al. [11] | Nai et al. [12] | Este proyecto |
|---|---|---|---|
| Quién consulta | la licitación (busca empresas) | el analista (quejas/expedientes) | el proveedor (busca convocatorias) |
| Qué se ordena | proveedores candidatos | licitaciones/expedientes similares | convocatorias abiertas |
| Etiqueta | participación/adjudicación histórica | clasificación de quejas | ofertó (positive-unlabeled) |
| Calendario | estático (sin corte temporal explícito) | estático | cortes rodantes + embargo (as-of) |
| Métrica | acierto en top-5 | clasificación / recuperación | NDCG@10 |
| Texto | features de la licitación | embeddings SBERT + coseno | TF-IDF (adoptado), BM25 y e5 (probados) |

Qué decisión de este proyecto se apoya en cada antecedente:

- **García Rodríguez et al. [11]** respalda que el ranking con ML es viable sobre datos de contratación, y hace
  explícito que **nuestra perspectiva es la inversa** (ellos recomiendan empresas para una licitación; nosotros
  convocatorias para una empresa). No se usa para sostener ninguna cifra nuestra.
- **Nai et al. [12]** usa embeddings de texto (SBERT) en documentos de contratación; es lo que **motivó probar
  embeddings densos (M5)**. Nuestro resultado (el TF-IDF rinde mejor dentro del modelo) es un **contraste**
  honesto con esa línea, no una confirmación.

Pendiente de precisar en el manuscrito: las cifras y afirmaciones atribuidas a cada paper (p. ej. "las features de
contenido dominan sobre las interacciones") deben citarse textualmente de la fuente; no se re-verificaron aquí y
conviene chequearlas contra el artículo antes de la entrega.

## 5. Verificación de atribuciones y cifras

- **REMYPE, referencia [2].** La cita atribuye el REMYPE al "Ministerio de la Producción del Perú", pero su propia
  URL es de `trabajo.gob.pe` (Ministerio de Trabajo y Promoción del Empleo, MTPE). Hay una inconsistencia. La
  verificación automática de las páginas oficiales falló (devolvieron error), así que **queda por confirmar a mano
  contra la norma**, pero la evidencia disponible (la URL) indica que la atribución correcta es **MTPE**, no
  PRODUCE. Recomendación: corregir a MTPE y confirmar con la norma que regula el registro.
- **Cifras generales de la p. 4.**
  - "≈ 2 500 ítems abiertos por lunes": **respaldada internamente** (mediana de candidatos por lunes = 2 451 en
    los datos; `data/gold/candidatos.parquet`).
  - "más de 1 millón de oportunidades al año" y "95 % de las empresas formales son MYPE": son cifras **externas**
    (CONOSCE / INEI-PRODUCE). Deben citar su fuente explícita o presentarse como aproximación; no se derivan de los
    datos del proyecto.

## 6. Qué conclusiones quedan limitadas (para la discusión)

- **Selección de la población:** todo resultado describe a **proveedores participantes** (los que ofertaron), no a
  las MYPE en general (punto 3).
- **Exposición:** la evaluación es **offline**; el log de exposición existe pero no hay piloto que mida si la
  recomendación cambia la conducta. No se afirman ahorro de tiempo ni efecto económico.
- **Censura de C5:** las etiquetas de C5 están incompletas; el resultado de arranque en frío con padrón es
  **exploratorio** (punto 4).
- **Dependencia entre consultas:** un proveedor aporta varios lunes; por eso toda la incertidumbre usa **bootstrap
  por proveedor**, y se reporta el promedio por consulta junto al promedio por proveedor (punto 3).

## Reproducir

Permutación: `data/experimentos/permutacion/resumen.json`. Diferencia diaria: bootstrap por proveedor sobre
`data/experimentos/diario/por_consulta.parquet` (campo `dia_lunes`). Errores: regla determinista sobre
`por_consulta.parquet` de `m2` y `baselines`, re-rankeando con los modelos `data/experimentos/m2/modelo_<corte>.txt`
y M1 con los pesos de `baselines/resumen.json`. Cifra de candidatos/lunes: `data/gold/candidatos.parquet`.
