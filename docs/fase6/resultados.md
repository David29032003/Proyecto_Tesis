# Fase 6: la región declarada y los embeddings densos

Generado con `make reporte`. Decisiones y criterios: ADR-014 y ADR-015.

## 1. El padrón reducido del RUC como fuente de región (ADR-014)

Snapshot `2026-11-12`, 2,733,851 RUCs con departamento de 18,524,016 en el archivo (15,790,165 no publican ubigeo).

### Cobertura de la región en los proveedores sin historial

| Fuente | Proveedores | Cobertura |
|---|---|---|
| REMYPE | 154 | 7.7 % |
| Padrón SUNAT | 1,377 | 68.9 % |
| Cualquiera | 1,403 | **70.2 %** |

Sobre 1,998 proveedores sin historial de las consultas de evaluación.

### El supuesto temporal, medido

El padrón es un snapshot sin vigencias y se usa as-of. El REMYPE sirve de control porque sí trae fecha de acreditación: si el departamento de domicilio no se moviera, las dos fuentes coincidirían siempre.

- Actores en las dos fuentes: **28,555**
- Coincide el departamento: **25,855 (90.5 %)**

| Año de la acreditación REMYPE | Actores | Coincide |
|---|---|---|
| 2009 | 678 | 93.5 % |
| 2010 | 4,323 | 90.5 % |
| 2011 | 3,126 | 90.7 % |
| 2012 | 3,015 | 90.0 % |
| 2013 | 3,165 | 90.2 % |
| 2014 | 2,816 | 88.9 % |
| 2015 | 3,470 | 90.5 % |
| 2016 | 3,807 | 90.5 % |
| 2017 | 4,155 | 91.9 % |

La coincidencia no se degrada con la antigüedad, así que el 9.5 % de discrepancia no es gente que se mudó: es una diferencia de base entre dos registros. Un departamento desactualizado solo puede apagar `f_depto_declarado`, o sea agregar ruido, y el ruido baja el NDCG@10 de M4 en vez de subirlo: **el sesgo va contra M4, no a su favor**.

### M4 con la región declarada

Mismo criterio del ADR-011, sin cambiarle una palabra. Lo que cambió es la cobertura del dato.

| Corte | Consultas | M4 | M2 | Diferencia [IC 95 %] | Relativa |
|---|---|---|---|---|---|
| C5 (confirmación) | 311 | 0.0979 | 0.0142 | +0.0837 [+0.0560, +0.1146] | +589.1% |
| C1–C4 (exploratorio) | 1851 | 0.0644 | 0.0120 | +0.0524 [+0.0440, +0.0608] | +435.3% |

El enrutador no rompe nada: en todas las consultas de C5 la diferencia global es +0.0058 [+0.0038, +0.0079].

- Gana en las consultas sin historial con el intervalo por encima de 0: **cumple**.
- No baja el NDCG@10 global: **cumple**.
- Decisión: **se adopta M4**.

#### Corrección por la segunda mirada a C5

C5 ya se usó una vez en la Fase 3b, para un resultado negativo. Mirarlo de nuevo infla la probabilidad de un falso positivo, así que se reporta el intervalo corregido (Bonferroni, bootstrap por proveedor con B = 10,000).

| Nivel | Diferencia de NDCG@10 | Excluye 0 |
|---|---|---|
| 95.0 % (el del ADR-011) | [+0.0564, +0.1135] | sí |
| 97.5 % (2 miradas) | [+0.0530, +0.1177] | sí |
| 99.0 % (conservador) | [+0.0488, +0.1225] | sí |

La adopción se sostiene a los tres niveles, así que la multiplicidad no cambia la conclusión.

#### Ablación de las columnas de M4

Pérdida de NDCG@10 en las consultas sin historial de C5 al quitar cada columna. Son las dos que pre-registró el ADR-011: hubo una tercera, `f_pop_depto_item`, que se midió (−0.0039 [−0.0196, +0.0132]) y se sacó por no aportar nada (ADR-014).

| Columna | Pérdida al quitarla [IC 95 %] | Relativa |
|---|---|---|
| `f_tipo_ruc` | +0.0034 [-0.0123, +0.0187] | +3.6% |
| `f_depto_declarado` | +0.0817 [+0.0527, +0.1126] | +505.6% |

## 2. M5: embeddings densos frente a TF-IDF (ADR-015)

Modelo `intfloat/multilingual-e5-small` en el commit `614241f6`, congelado, 384 dimensiones, cargado de la caché local sin red. 517,559 textos distintos de 706,214 ítems. Centrado con los ítems visibles antes del 2025-03-03, igual que el TF-IDF.

Dos variantes, con **los hiperparámetros de M2** (no se corre grilla nueva, porque ajustarla para M5 y no para M2 sesgaría la comparación):

| Variante | Columnas de texto | Qué pregunta responde |
|---|---|---|
| M5a | `x_texto_cos` + `x_emb_cos` | ¿el embedding aporta algo que el TF-IDF no tiene? |
| M5b | solo `x_emb_cos` | ¿cuál representación es mejor, a solas? |

| Modelo | V | C1 | C2 | C3 | C4 | C1–C4 |
|---|---|---|---|---|---|---|
| M5a | 0.5111 | 0.4770 | 0.4617 | 0.5629 | 0.5150 | 0.5042 |
| M5b | 0.4916 | 0.4585 | 0.4439 | 0.5405 | 0.5017 | 0.4861 |

### Criterio del ADR-007 aplicado a M5a

| Corte | M5a | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5111 | 0.5016 | +0.0095 [+0.0059, +0.0129] | +1.9% | 6500 |
| C1 | 0.4770 | 0.4729 | +0.0041 [+0.0001, +0.0081] | +0.9% | 6500 |
| C2 | 0.4617 | 0.4517 | +0.0100 [+0.0062, +0.0136] | +2.2% | 6500 |
| C3 | 0.5629 | 0.5516 | +0.0113 [+0.0073, +0.0156] | +2.1% | 6500 |
| C4 | 0.5150 | 0.5131 | +0.0019 [-0.0015, +0.0054] | +0.4% | 6500 |
| C1–C4 | 0.5042 | 0.4973 | +0.0068 [+0.0048, +0.0087] | +1.4% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [+0.0048, +0.0087] → **cumple**.
- Proveedores sin historial: 0.0144 contra 0.0120, o sea +0.00236 de NDCG@10 (+19.6% relativo, n = 1,851) → **cumple**.
- Decisión: **no se adopta M5a**.

### Criterio del ADR-007 aplicado a M5b

| Corte | M5b | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.4916 | 0.5016 | -0.0100 [-0.0153, -0.0047] | -2.0% | 6500 |
| C1 | 0.4585 | 0.4729 | -0.0144 [-0.0193, -0.0089] | -3.1% | 6500 |
| C2 | 0.4439 | 0.4517 | -0.0078 [-0.0131, -0.0027] | -1.7% | 6500 |
| C3 | 0.5405 | 0.5516 | -0.0111 [-0.0167, -0.0057] | -2.0% | 6500 |
| C4 | 0.5017 | 0.5131 | -0.0114 [-0.0164, -0.0064] | -2.2% | 6500 |
| C1–C4 | 0.4861 | 0.4973 | -0.0112 [-0.0138, -0.0084] | -2.2% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [-0.0138, -0.0084] → **no cumple**.
- Proveedores sin historial: 0.0115 contra 0.0120, o sea -0.00057 de NDCG@10 (-4.7% relativo, n = 1,851) → **cumple**.
- Decisión: **no se adopta M5b**.

### Cómo se reparte la ganancia dentro de M5a

Si el embedding le comiera la ganancia al TF-IDF sin mover el NDCG@10, las dos columnas medirían lo mismo. No es lo que pasa: `x_emb_cos` se lleva su parte y `x_texto_cos` sigue siendo la primera, así que son complementarias.

| Corte | `x_texto_cos` | `x_emb_cos` |
|---|---|---|
| C1 | 53.6 % | 16.29 % |
| C2 | 51.21 % | 15.67 % |
| C3 | 51.52 % | 15.66 % |
| C4 | 52.96 % | 15.83 % |

### Concentración del top-10

| Modelo | cobertura@10 | gini_items@10 | gini_entidades@10 | top1pct_items@10 | diversidad@10 | novedad@10 |
|---|---|---|---|---|---|---|
| M5a | 0.859 | 0.592 | 0.763 | 0.099 | 0.517 | 0.268 |
| M5b | 0.861 | 0.590 | 0.766 | 0.100 | 0.517 | 0.247 |

Costo del embebido: 133 minutos en CPU, de una sola vez.
