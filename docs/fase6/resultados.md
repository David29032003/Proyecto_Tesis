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
| C5 (confirmación) | 311 | 0.0889 | 0.0123 | +0.0766 [+0.0541, +0.1023] | +621.5% |
| C1–C4 (exploratorio) | 1851 | 0.0678 | 0.0122 | +0.0556 [+0.0469, +0.0643] | +456.1% |

El enrutador no rompe nada: en todas las consultas de C5 la diferencia global es +0.0053 [+0.0037, +0.0070].

- Gana en las consultas sin historial con el intervalo por encima de 0: **cumple**.
- No baja el NDCG@10 global: **cumple**.
- Decisión: **se adopta M4**.

#### Corrección por la segunda mirada a C5

C5 ya se usó una vez en la Fase 3b, para un resultado negativo. Mirarlo de nuevo infla la probabilidad de un falso positivo, así que se reporta el intervalo corregido (Bonferroni, bootstrap por proveedor con B = 10,000).

| Nivel | Diferencia de NDCG@10 | Excluye 0 |
|---|---|---|
| 95.0 % (el del ADR-011) | [+0.0540, +0.1013] | sí |
| 97.5 % (2 miradas) | [+0.0504, +0.1051] | sí |
| 99.0 % (conservador) | [+0.0469, +0.1095] | sí |

La adopción se sostiene a los tres niveles, así que la multiplicidad no cambia la conclusión.

#### Ablación de las columnas de M4

Pérdida de NDCG@10 en las consultas sin historial de C5 al quitar cada columna. Son las dos que pre-registró el ADR-011: hubo una tercera, `f_pop_depto_item`, que se midió (−0.0039 [−0.0196, +0.0132]) y se sacó por no aportar nada (ADR-014).

| Columna | Pérdida al quitarla [IC 95 %] | Relativa |
|---|---|---|
| `f_tipo_ruc` | -0.0044 [-0.0192, +0.0099] | -4.8% |
| `f_depto_declarado` | +0.0640 [+0.0384, +0.0901] | +256.3% |

## 2. M5: embeddings densos frente a TF-IDF (ADR-015)

Modelo `intfloat/multilingual-e5-small` en el commit `614241f6`, congelado, 384 dimensiones, cargado de la caché local sin red. 517,559 textos distintos de 706,214 ítems. Centrado con los ítems visibles antes del 2025-03-03, igual que el TF-IDF.

Dos variantes, con **los hiperparámetros de M2** (no se corre grilla nueva, porque ajustarla para M5 y no para M2 sesgaría la comparación):

| Variante | Columnas de texto | Qué pregunta responde |
|---|---|---|
| M5a | `x_texto_cos` + `x_emb_cos` | ¿el embedding aporta algo que el TF-IDF no tiene? |
| M5b | solo `x_emb_cos` | ¿cuál representación es mejor, a solas? |

| Modelo | V | C1 | C2 | C3 | C4 | C1–C4 |
|---|---|---|---|---|---|---|
| M5a | 0.5085 | 0.4786 | 0.4575 | 0.5617 | 0.5153 | 0.5033 |
| M5b | 0.4948 | 0.4592 | 0.4418 | 0.5422 | 0.5029 | 0.4865 |

### Criterio del ADR-007 aplicado a M5a

| Corte | M5a | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5085 | 0.5016 | +0.0069 [+0.0034, +0.0102] | +1.4% | 6500 |
| C1 | 0.4786 | 0.4723 | +0.0063 [+0.0025, +0.0104] | +1.3% | 6500 |
| C2 | 0.4575 | 0.4542 | +0.0033 [-0.0008, +0.0070] | +0.7% | 6500 |
| C3 | 0.5617 | 0.5545 | +0.0072 [+0.0032, +0.0111] | +1.3% | 6500 |
| C4 | 0.5153 | 0.5093 | +0.0060 [+0.0025, +0.0092] | +1.2% | 6500 |
| C1–C4 | 0.5033 | 0.4976 | +0.0057 [+0.0037, +0.0077] | +1.1% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [+0.0037, +0.0077] → **cumple**.
- Proveedores sin historial: 0.0109 contra 0.0122, o sea -0.00128 de NDCG@10 (-10.5% relativo, n = 1,851) → **no cumple**.
- Decisión: **no se adopta M5a**.

### Criterio del ADR-007 aplicado a M5b

| Corte | M5b | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.4948 | 0.5016 | -0.0069 [-0.0122, -0.0017] | -1.4% | 6500 |
| C1 | 0.4592 | 0.4723 | -0.0132 [-0.0185, -0.0076] | -2.8% | 6500 |
| C2 | 0.4418 | 0.4542 | -0.0125 [-0.0179, -0.0074] | -2.7% | 6500 |
| C3 | 0.5422 | 0.5545 | -0.0123 [-0.0181, -0.0068] | -2.2% | 6500 |
| C4 | 0.5029 | 0.5093 | -0.0064 [-0.0113, -0.0010] | -1.3% | 6500 |
| C1–C4 | 0.4865 | 0.4976 | -0.0111 [-0.0138, -0.0083] | -2.2% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo en C1–C4: [-0.0138, -0.0083] → **no cumple**.
- Proveedores sin historial: 0.0127 contra 0.0122, o sea +0.00054 de NDCG@10 (+4.4% relativo, n = 1,851) → **cumple**.
- Decisión: **no se adopta M5b**.

### Cómo se reparte la ganancia dentro de M5a

Si el embedding le comiera la ganancia al TF-IDF sin mover el NDCG@10, las dos columnas medirían lo mismo. No es lo que pasa: `x_emb_cos` se lleva su parte y `x_texto_cos` sigue siendo la primera, así que son complementarias.

| Corte | `x_texto_cos` | `x_emb_cos` |
|---|---|---|
| C1 | 53.32 % | 16.1 % |
| C2 | 52.89 % | 16.31 % |
| C3 | 51.53 % | 16.07 % |
| C4 | 51.91 % | 15.4 % |

### Concentración del top-10

| Modelo | cobertura@10 | gini_items@10 | gini_entidades@10 | top1pct_items@10 | diversidad@10 | novedad@10 |
|---|---|---|---|---|---|---|
| M5a | 0.861 | 0.590 | 0.764 | 0.098 | 0.519 | 0.270 |
| M5b | 0.861 | 0.590 | 0.768 | 0.100 | 0.516 | 0.248 |

Costo del embebido: 133 minutos en CPU, de una sola vez.
