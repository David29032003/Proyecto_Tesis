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
| M6a | 0.5043 | 0.4752 | 0.4551 | 0.5571 | 0.5132 | 0.5002 |
| M6b | 0.5010 | 0.4670 | 0.4358 | 0.5461 | 0.5109 | 0.4900 |

### Criterio del ADR-007 aplicado a M6a

| Corte | M6a | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5043 | 0.5016 | +0.0027 [-0.0003, +0.0058] | +0.5% | 6500 |
| C1 | 0.4752 | 0.4723 | +0.0029 [-0.0002, +0.0061] | +0.6% | 6500 |
| C2 | 0.4551 | 0.4542 | +0.0009 [-0.0024, +0.0042] | +0.2% | 6500 |
| C3 | 0.5571 | 0.5545 | +0.0026 [-0.0006, +0.0061] | +0.5% | 6500 |
| C4 | 0.5132 | 0.5093 | +0.0039 [+0.0010, +0.0069] | +0.8% | 6500 |
| C1–C4 | 0.5002 | 0.4976 | +0.0026 [+0.0009, +0.0042] | +0.5% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [+0.0009, +0.0042] → **cumple**.
- Proveedores sin historial: 0.0125 contra 0.0122, o sea +0.00033 de NDCG@10 (+2.7% relativo, n = 1,851) → **cumple**.
- Decisión: **no se adopta M6a**.

### Criterio del ADR-007 aplicado a M6b

| Corte | M6b | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5010 | 0.5016 | -0.0006 [-0.0041, +0.0030] | -0.1% | 6500 |
| C1 | 0.4670 | 0.4723 | -0.0053 [-0.0091, -0.0017] | -1.1% | 6500 |
| C2 | 0.4358 | 0.4542 | -0.0184 [-0.0223, -0.0146] | -4.0% | 6500 |
| C3 | 0.5461 | 0.5545 | -0.0084 [-0.0122, -0.0045] | -1.5% | 6500 |
| C4 | 0.5109 | 0.5093 | +0.0016 [-0.0019, +0.0050] | +0.3% | 6500 |
| C1–C4 | 0.4900 | 0.4976 | -0.0076 [-0.0097, -0.0056] | -1.5% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [-0.0097, -0.0056] → **no cumple**.
- Proveedores sin historial: 0.0092 contra 0.0122, o sea -0.00302 de NDCG@10 (-24.8% relativo, n = 1,851) → **no cumple**.
- Decisión: **no se adopta M6b**.

### Las tres representaciones de texto, a solas

Cada fila reemplaza la única feature de texto de M2 por otra representación y se mide el NDCG@10 en C1–C4. Es el cierre del estudio de representación que abrió el ADR-015.

| Representación | NDCG@10 (C1–C4) | Diferencia vs M2 | Qué es |
|---|---|---|---|
| Coseno TF-IDF (M2) | 0.4976 | — | la que usa el modelo adoptado |
| BM25 (M6b) | 0.4900 | -0.0076 | mejor ponderación léxica |
| Embedding denso (M5b) | 0.4865 | -0.0111 | similitud semántica |

### Correlación entre las tres representaciones

Pearson sobre 53,644,000 pares de C1–C4: TF-IDF~BM25 **0.961**, TF-IDF~embedding 0.538, BM25~embedding 0.551. BM25 y el coseno TF-IDF miden casi lo mismo (son los dos léxicos); el embedding mide algo distinto de los dos.

### Cómo se reparte la ganancia dentro de M6a

| Corte | `x_texto_cos` | `x_bm25` |
|---|---|---|
| C1 | 53.08 % | 12.73 % |
| C2 | 53.13 % | 12.32 % |
| C3 | 53.44 % | 12.96 % |
| C4 | 53.47 % | 12.81 % |

## 2. M7: reordenamiento por diversidad con MMR (ADR-017)

MMR reordena el top-50 de M2 maximizando `λ·relevancia − (1−λ)·similitud con lo ya elegido`. Con λ = 1 no reordena nada (es M2); al bajar λ entra diversidad a costa de NDCG@10. No se le aplica el criterio de +5 %: por construcción MMR solo puede bajar el NDCG, así que se mide el canje.

| λ | NDCG@10 | Relativa vs M2 | diversidad@10 | cobertura@10 | gini_items@10 | novedad@10 | Caída < 5 % |
|---|---|---|---|---|---|---|---|
| 1.0 | 0.4976 | +0.0% | 0.517 | 0.8566 | 0.594 | 0.2602 | sí |
| 0.9 | 0.4983 | +0.1% | 0.5395 | 0.8588 | 0.5916 | 0.2668 | sí |
| 0.8 | 0.4974 | -0.0% | 0.5646 | 0.8594 | 0.5908 | 0.2759 | sí |
| 0.7 | 0.4933 | -0.9% | 0.5919 | 0.8578 | 0.5917 | 0.2881 | sí |
| 0.5 | 0.4649 | -6.6% | 0.6655 | 0.843 | 0.6005 | 0.3314 | **no** |

El λ más agresivo que mantiene la caída de NDCG@10 por debajo del 5 % en los cuatro cortes es **λ = 0.7**: sube la diversidad@10 de 0.517 a 0.5919 cediendo -0.9% de NDCG@10. Queda como capa opcional de reordenamiento; el modelo servido por defecto sigue siendo M2 (o M4 en frío).
