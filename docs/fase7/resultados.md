# Fase 7: BM25 y reordenamiento por diversidad

Generado con `make reporte`. Decisiones y criterios: ADR-016 y ADR-017.

## 1. M6: BM25 frente al coseno TF-IDF (ADR-016)

BM25 con `k1 = 1.5` y `b = 0.75` (los valores por defecto del método, no ajustados), longitud media de documento 13.41 términos. Mismo vocabulario y misma disciplina as-of que el TF-IDF; no agrega ninguna dependencia ni cómputo pesado.

| Variante | Columnas de texto | Qué pregunta responde |
|---|---|---|
| M6a | `x_texto_cos` + `x_bm25` | ¿BM25 aporta algo que el coseno TF-IDF no tiene? |
| M6b | solo `x_bm25` | de los dos métodos léxicos, ¿cuál ordena mejor a solas? |

| Modelo | V | C1 | C2 | C3 | C4 | C1–C4 |
|---|---|---|---|---|---|---|
| M6a | 0.5019 | 0.4703 | 0.4535 | 0.5588 | 0.5159 | 0.4996 |
| M6b | 0.4985 | 0.4682 | 0.4475 | 0.5528 | 0.5086 | 0.4942 |

### Criterio del ADR-007 aplicado a M6a

| Corte | M6a | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5019 | 0.5016 | +0.0004 [-0.0028, +0.0033] | +0.1% | 6500 |
| C1 | 0.4703 | 0.4729 | -0.0026 [-0.0060, +0.0010] | -0.5% | 6500 |
| C2 | 0.4535 | 0.4517 | +0.0018 [-0.0013, +0.0051] | +0.4% | 6500 |
| C3 | 0.5588 | 0.5516 | +0.0072 [+0.0039, +0.0108] | +1.3% | 6500 |
| C4 | 0.5159 | 0.5131 | +0.0028 [-0.0004, +0.0062] | +0.6% | 6500 |
| C1–C4 | 0.4996 | 0.4973 | +0.0023 [+0.0006, +0.0040] | +0.5% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [+0.0006, +0.0040] → **cumple**.
- Proveedores sin historial: 0.0120 contra 0.0120, o sea -0.00002 de NDCG@10 (-0.2% relativo, n = 1,851) → **cumple**.
- Decisión: **no se adopta M6a**.

### Criterio del ADR-007 aplicado a M6b

| Corte | M6b | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.4985 | 0.5016 | -0.0031 [-0.0070, +0.0005] | -0.6% | 6500 |
| C1 | 0.4682 | 0.4729 | -0.0048 [-0.0085, -0.0013] | -1.0% | 6500 |
| C2 | 0.4475 | 0.4517 | -0.0042 [-0.0078, -0.0004] | -0.9% | 6500 |
| C3 | 0.5528 | 0.5516 | +0.0012 [-0.0028, +0.0050] | +0.2% | 6500 |
| C4 | 0.5086 | 0.5131 | -0.0045 [-0.0081, -0.0010] | -0.9% | 6500 |
| C1–C4 | 0.4942 | 0.4973 | -0.0031 [-0.0050, -0.0013] | -0.6% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [-0.0050, -0.0013] → **no cumple**.
- Proveedores sin historial: 0.0102 contra 0.0120, o sea -0.00179 de NDCG@10 (-14.9% relativo, n = 1,851) → **no cumple**.
- Decisión: **no se adopta M6b**.

### Las tres representaciones de texto, a solas

Cada fila reemplaza la única feature de texto de M2 por otra representación y se mide el NDCG@10 en C1–C4. Es el cierre del estudio de representación que abrió el ADR-015.

| Representación | NDCG@10 (C1–C4) | Diferencia vs M2 | Qué es |
|---|---|---|---|
| Coseno TF-IDF (M2) | 0.4973 | — | la que usa el modelo adoptado |
| BM25 (M6b) | 0.4942 | -0.0031 | mejor ponderación léxica |
| Embedding denso (M5b) | 0.4861 | -0.0112 | similitud semántica |

### Correlación entre las tres representaciones

Pearson sobre 53,644,000 pares de C1–C4: TF-IDF~BM25 **0.961**, TF-IDF~embedding 0.538, BM25~embedding 0.551. BM25 y el coseno TF-IDF miden casi lo mismo (son los dos léxicos); el embedding mide algo distinto de los dos.

### Cómo se reparte la ganancia dentro de M6a

| Corte | `x_texto_cos` | `x_bm25` |
|---|---|---|
| C1 | 55.79 % | 13.14 % |
| C2 | 53.45 % | 12.81 % |
| C3 | 53.2 % | 12.61 % |
| C4 | 52.26 % | 12.44 % |

## 2. M7: reordenamiento por diversidad con MMR (ADR-017)

MMR reordena el top-50 de M2 maximizando `λ·relevancia − (1−λ)·similitud con lo ya elegido`. Con λ = 1 no reordena nada (es M2); al bajar λ entra diversidad a costa de NDCG@10. No se le aplica el criterio de +5 %: por construcción MMR solo puede bajar el NDCG, así que se mide el canje.

| λ | NDCG@10 | Relativa vs M2 | diversidad@10 | cobertura@10 | gini_items@10 | novedad@10 | Caída < 5 % |
|---|---|---|---|---|---|---|---|
| 1.0 | 0.4973 | +0.0% | 0.5155 | 0.8573 | 0.5935 | 0.2596 | sí |
| 0.9 | 0.4983 | +0.2% | 0.5383 | 0.8597 | 0.5912 | 0.2659 | sí |
| 0.8 | 0.4971 | -0.1% | 0.5632 | 0.8603 | 0.5907 | 0.2747 | sí |
| 0.7 | 0.4925 | -1.0% | 0.5918 | 0.859 | 0.5914 | 0.2869 | sí |
| 0.5 | 0.4647 | -6.6% | 0.6644 | 0.8442 | 0.6 | 0.3291 | **no** |

El λ más agresivo que mantiene la caída de NDCG@10 por debajo del 5 % en los cuatro cortes es **λ = 0.7**: sube la diversidad@10 de 0.5155 a 0.5918 cediendo -1.0% de NDCG@10. Queda como capa opcional de reordenamiento; el modelo servido por defecto sigue siendo M2 (o M4 en frío).
