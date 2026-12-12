# Punto 5 del dictamen: correspondencia entre fundamentos, fórmulas y código

Fecha: 2026-12-05. Corrige las fórmulas del manuscrito para que describan lo que hace el código, aclara los
denominadores de la ablación, aísla el poder de la similitud de texto y de la no linealidad, explica el
contraejemplo de MMR, y agrega un ejemplo a mano y la justificación del costo.

## 1. La fórmula del TF-IDF (corrección)

El manuscrito (p. 7) escribe el peso como `tf · log(N/df)`. El código (`ml/texto.py`,
`TfidfVectorizer(sublinear_tf=True, min_df=5, max_df=0.2, max_features=50 000)` con los valores por defecto de
scikit-learn) calcula algo distinto, y la fórmula debe decir:

- **Frecuencia sublineal:** `tf' = 1 + ln(tf)` para `tf > 0` (no `tf`).
- **IDF suavizada:** `idf = ln((1 + N) / (1 + df)) + 1` (no `log(N/df)`).
- **Normalización L2:** cada vector se divide por su norma; la similitud es el producto punto de los vectores
  normalizados, es decir el **coseno**.

Fórmula corregida del peso del término `w` en el documento `d`:
```
peso(w, d) = (1 + ln(tf(w,d))) · (ln((1 + N) / (1 + df(w))) + 1),   luego se normaliza en L2
```

## 2. El perfil del proveedor y los pesos de atribución (corrección)

El perfil de texto del proveedor es la **suma de los vectores TF-IDF de los ítems a los que ofertó**, pesada por
la regla de atribución, y luego normalizada (`ml/features.py`, `texto()`). Dos correcciones sobre el manuscrito:

- Los pesos de la regla de atribución **no son un descuento por antigüedad**. Distinguen el **tipo de
  participación**: oferta directa con el propio RUC pesa **1.0** (regla v1); oferta dentro de un consorcio pesa
  **0.5** (regla v2) (`pipelines/oro.py`, `interacciones()`; ADR-005). No hay ningún decaimiento temporal en la
  agregación del perfil: un ítem viejo y uno reciente del mismo tipo pesan igual.
- En la variante **BM25** (M6), la "consulta" del proveedor se arma igual pero con **frecuencias de término
  crudas** (no TF-IDF), se normaliza en L2, y el puntaje es su producto con los pesos BM25 del lado documento
  (`ml/features.py::bm25`, sobre las matrices que arma `ml/texto.py`): el ítem es el "documento" y el perfil del
  proveedor es la "consulta".

(La redacción vieja del marco teórico que hablaba de "una regla de atribución temporal que favorece las ofertas
más recientes" es incorrecta y se reemplaza por esta.)

## 3. Los denominadores de la ablación (aclaración)

Tres números distintos que el manuscrito mezclaba:

- **57.3 % (importancia por ganancia):** es la fracción de la **ganancia acumulada de las divisiones de los
  árboles** que recae en `x_texto_cos` (lo reporta LightGBM). No es una fracción de NDCG.
- **Pérdida de ablación 0.0624:** al quitar la familia de texto y reentrenar, el NDCG@10 en C1–C4 baja 0.0624.
- **El relativo depende del denominador:** respecto del **modelo completo** (0.4973) son `0.0624 / 0.4973 ≈
  12.5 %`; respecto del **modelo sin texto** (0.4973 − 0.0624 = 0.4349) son `0.0624 / 0.4349 ≈ 14.3 %`. El
  manuscrito reportaba 14.3 % (referencia: modelo sin texto). Se especifica el denominador en la tabla.

Además, **las ablaciones por familia no son aditivas**: la suma de las pérdidas de todas las familias no da la
ganancia total del modelo, porque las features comparten información (texto, rubro y entidad se solapan).

## 4. El poder de la similitud de texto, a solas

Para aislar el poder de cada representación —como pide el dictamen— se ordenó el mismo catálogo **solo** por esa
similitud (sin las otras 43 features), NDCG@10 en C1–C4:

| Representación, a solas | NDCG@10 |
|---|---|
| BM25 (`x_bm25`) | 0.3466 |
| Coseno TF-IDF (`x_texto_cos`) | 0.3291 |
| Embedding denso (`x_emb_cos`) | 0.3221 |
| (referencia: M2 completo) | 0.4973 |

Matiz importante: **a solas, BM25 es la mejor de las tres** (0.3466). Esto no contradice la conclusión de la Fase
7 (que, **dentro del modelo completo**, reemplazar el TF-IDF por BM25 —M6b— rinde un poco menos): una feature
puede ser mejor sola y peor en combinación, porque el GBDT la usa junto con las demás y ahí pesa cómo interactúa.
La conclusión se precisa: como señal única las tres representaciones léxicas/densas quedan entre 0.32 y 0.35, con
BM25 al frente; dentro de M2, el coseno TF-IDF es el que mejor combina.

## 5. Cuánto añade la no linealidad (referencia lineal)

Para separar "mejores pesos" de "interacciones no lineales" se ajustó una **referencia lineal** (regresión
logística sobre las 44 features estandarizadas, una por corte) y se evaluó en C1–C4:

| Modelo | NDCG@10 (C1–C4) |
|---|---|
| M1 (lineal, pesos fijos elegidos en V) | 0.4147 |
| Lineal ajustado (logística, 44 features) | 0.4203 |
| M2 (GBDT) | 0.4973 |

Lectura: un modelo **lineal** con las 44 features llega apenas a 0.4203 —casi lo mismo que M1 con pesos a mano—,
mientras que el GBDT llega a 0.4973. **La no linealidad (las interacciones entre features que capturan los
árboles) aporta ≈ 0.077 de NDCG@10**, que es el grueso de la ventaja de M2 sobre M1 (+0.0826). No es que M2
"pese mejor" las features: es que modela interacciones que un lineal no puede.

## 6. M3: la baja densidad es plausible, no demostrada

M3 (dos torres) llega a 0.2821 (0.2801 corregido), muy por debajo de M2. La densidad de 0.002 % de la matriz
proveedor×ítem es una explicación **plausible**, pero atribuirle toda la diferencia exigiría aislarla de la
optimización (hiperparámetros, épocas) y de la representación (SVD de 64 dim del texto frente al TF-IDF completo).
Se reporta como explicación probable, no como causa demostrada.

## 7. El contraejemplo del cuadro de MMR

Al bajar λ de 1 a 0.9, el NDCG@10 **sube** (0.4973 → 0.4983) mientras la diversidad también sube; con λ = 0.5 el
NDCG cae a 0.4647. No es contradictorio: MMR reordena penalizando el parecido con lo ya elegido. Si dos ítems casi
idénticos estaban juntos arriba y uno de ellos no era el relevante observado, bajarlo y subir otro ítem puede
**acercar un positivo a una posición con menos descuento** `1/log2(i+1)`, y el NDCG sube un poco. Con λ muy bajo la
penalización por diversidad domina y empuja positivos hacia abajo, y el NDCG cae. El efecto no es monótono porque
mover un ítem relevante cambia el descuento que recibe, para bien o para mal.

**La matriz de similitud de MMR no es la del catálogo completo.** MMR (`ml/mmr.py`, `CABEZA = 50`) reordena solo
el **top-50** de M2 y forma una matriz de similitud de **50 × 50** sobre esa cabeza, no `nc × nc` sobre los ~2 500
candidatos. Por eso el costo del reordenamiento es despreciable frente a la evaluación.

## 8. Ejemplo a mano (coseno, NDCG y desempate)

Un proveedor cuyo perfil de texto es "laptop" (vector normalizado `[1, 0, 0]` en el vocabulario
`[laptop, impresora, servicio]`). Tres candidatos, con su etiqueta observada (1 = ofertó):

| Candidato | Texto | Vector | Coseno con el perfil | Etiqueta |
|---|---|---|---|---|
| A | "laptop" | [1, 0, 0] | 1.000 | 1 |
| B | "impresora laptop" | [1, 1, 0] | 0.707 | 0 |
| C | "servicio" | [0, 0, 1] | 0.000 | 1 |

Orden por coseno: A, B, C. NDCG@3 con ganancia `2^r − 1` y descuento `1/log2(i+1)`:
`DCG = 1/log2(2) + 0/log2(3) + 1/log2(4) = 1 + 0 + 0.5 = 1.5`; el orden ideal (los dos positivos arriba) da
`IDCG = 1 + 1/log2(3) = 1.6309`; **NDCG@3 = 1.5 / 1.6309 = 0.9197**.

El desempate importa: si A y B empataran en coseno (0.8) y C tuviera 0.3, romper el empate por `item_key` (A antes
que B) da NDCG = 0.9197, pero el orden inverso (B antes que A) daría 0.6934. Por eso el desempate es determinista
por `item_key` (`ml/evaluacion.py`, `argsort` estable sobre el orden de `ci`): sin él, el NDCG dependería del azar
del orden de llegada.

## 9. Costo (complejidad)

- **M2 (servir un lunes):** ordenar `nc` candidatos (mediana ≈ 2 500) cuesta `nc ×` (árboles × profundidad). M2
  usa ≈ 200–290 árboles por corte con `num_leaves = 63`. Es lineal en el número de candidatos.
- **Perfil de texto:** construir el perfil del proveedor cuesta `(nº de ofertas conocidas del proveedor) ×` (no
  ceros por ítem en el vocabulario de 50 000); la similitud con cada candidato es un producto punto disperso.
- **Embedding (M5):** una pasada única del modelo congelado por los 517 559 textos distintos (133 min en CPU, de
  una sola vez); al servir, solo productos punto en 384 dimensiones.
- **MMR (M7):** sobre la cabeza de 50, una matriz 50 × 50 por consulta; despreciable.

## Qué se ajusta en el manuscrito

- Reescribir la fórmula del TF-IDF (sección 1).
- Corregir la descripción de los pesos de atribución: directa 1.0 / consorcio 0.5, sin descuento por antigüedad.
- Especificar el denominador del 14.3 % (modelo sin texto) y agregar el 12.5 % (modelo completo); aclarar que las
  ablaciones no son aditivas.
- Agregar la tabla de "similitud a solas" y la referencia lineal (no linealidad ≈ 0.077).
- Agregar el ejemplo a mano y la justificación del costo.
- Matizar M3 (baja densidad plausible, no demostrada) y aclarar la matriz 50 × 50 de MMR.

## Reproducir

Fórmulas: `ml/texto.py`, `ml/features.py` (`texto`, `bm25`). Similitud a solas y referencia lineal: se ordena la
evaluación de C1–C4 por la feature o por la logística ajustada a cada corte sobre `mo.FEATURES`. El ejemplo a mano
se verifica con la aritmética de `ml/evaluacion.py`.
