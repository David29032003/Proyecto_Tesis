# Fase 3: resultados de M2, ablación y M3

Generado con `make reporte` (commit `7aa8768`, oro `20261204T212329`). Protocolo y criterios: ADR-010.

## M2: LightGBM con LambdaRank

Grilla en V:

| Parámetros | NDCG@10 en V | Árboles |
|---|---|---|
| `{'num_leaves': 31, 'min_data_in_leaf': 50}` | 0.4968 | 168 |
| `{'num_leaves': 31, 'min_data_in_leaf': 200}` | 0.5006 | 264 |
| `{'num_leaves': 63, 'min_data_in_leaf': 50}` | 0.5016 | 312 |
| `{'num_leaves': 63, 'min_data_in_leaf': 200}` | 0.4979 | 145 |

Elegido: `{'num_leaves': 63, 'min_data_in_leaf': 50}`.

Entrenamiento por corte:

| Corte | Consultas | Filas | Positivos | Árboles |
|---|---|---|---|---|
| V | 18600 | 1897772 | 37772 | 312 |
| C1 | 18600 | 1897260 | 37260 | 281 |
| C2 | 18600 | 1896103 | 36103 | 209 |
| C3 | 18600 | 1895194 | 35194 | 160 |
| C4 | 18600 | 1893974 | 33974 | 257 |

### Criterio de la Fase 3 (M2 frente a B)

| Corte | M2 | M1 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5016 | 0.4221 | +0.0794 [+0.0719, +0.0868] | +18.8% | 6500 |
| C1 | 0.4729 | 0.3979 | +0.0750 [+0.0676, +0.0816] | +18.8% | 6500 |
| C2 | 0.4517 | 0.3796 | +0.0720 [+0.0652, +0.0788] | +19.0% | 6500 |
| C3 | 0.5516 | 0.4667 | +0.0849 [+0.0765, +0.0929] | +18.2% | 6500 |
| C4 | 0.5131 | 0.4147 | +0.0984 [+0.0912, +0.1062] | +23.7% | 6500 |
| C1–C4 | 0.4973 | 0.4147 | +0.0826 [+0.0789, +0.0866] | +19.9% | 26000 |

- Cortes de prueba donde M2 gana con el intervalo por encima de 0: C1, C2, C3, C4 → condición de cortes: **cumple**.
- Segmentos con caída mayor a 5 %: ninguno → condición de segmentos: **cumple**.
- Decisión: **se adopta M2**.

Por segmento (C1–C4):

| Segmento | Consultas | M2 | M1 | Relativa |
|---|---|---|---|---|
| con_historial=False | 1851 | 0.0120 | 0.0031 | +293.4% |
| con_historial=True | 24149 | 0.5345 | 0.4463 | +19.8% |
| actividad=1-4 | 3506 | 0.4902 | 0.4232 | +15.8% |
| actividad=5-49 | 10784 | 0.5460 | 0.4668 | +17.0% |
| actividad=50+ | 9859 | 0.5377 | 0.4321 | +24.5% |
| actividad=sin_historial | 1851 | 0.0120 | 0.0031 | +293.4% |
| mype_estado=acreditada | 7792 | 0.5433 | 0.4542 | +19.6% |
| mype_estado=no_mype_por_ventas | 1480 | 0.5877 | 0.4832 | +21.6% |
| mype_estado=sin_informacion | 16728 | 0.4679 | 0.3903 | +19.9% |
| region=lima_callao | 10354 | 0.5296 | 0.4577 | +15.7% |
| region=resto | 13795 | 0.5382 | 0.4377 | +23.0% |
| region=sin_historial | 1851 | 0.0120 | 0.0031 | +293.4% |

Todas las métricas (C1–C4 juntos):

| Modelo | ndcg@10 | precision@10 | recall@10 | hitrate@10 | map@10 | ndcg_gano@10 | ndcg@5 | ndcg@20 |
|---|---|---|---|---|---|---|---|---|
| M2 | 0.4973 | 0.1061 | 0.6464 | 0.7086 | 0.4291 | 0.4939 | 0.4609 | 0.5236 |
| M1 | 0.4147 | 0.0900 | 0.5547 | 0.6258 | 0.3501 | 0.4115 | 0.3806 | 0.4430 |

Cobertura y concentración del top-10 (promedio de C1–C4):

| Modelo | cobertura@10 | gini_items@10 | gini_entidades@10 | top1pct_items@10 | diversidad@10 | novedad@10 |
|---|---|---|---|---|---|---|
| M2 | 0.857 | 0.594 | 0.766 | 0.100 | 0.516 | 0.260 |
| M1 | 0.826 | 0.632 | 0.757 | 0.124 | 0.373 | 0.198 |

Importancia (ganancia promedio en C1–C4, las 15 primeras):

| Feature | Parte de la ganancia |
|---|---|
| `x_texto_cos` | 57.6% |
| `x_depto_share` | 11.2% |
| `x_grupo_share` | 6.2% |
| `x_entidad_dias` | 3.2% |
| `x_grupo_n` | 1.4% |
| `x_entidad_n` | 1.3% |
| `p_log_ofertas` | 1.2% |
| `x_monto_dif` | 1.2% |
| `i_familia` | 1.1% |
| `i_grupo_ofertas_item` | 1.1% |
| `p_frac_bienes` | 1.1% |
| `x_prov_share` | 1.1% |
| `i_entidad_ofertas_item` | 1.0% |
| `i_log_monto` | 1.0% |
| `x_depto_principal` | 0.9% |

## Ablación (H-03)

Pérdida de NDCG@10 al quitar cada familia (M2 completo menos M2 sin la familia). Positivo = la familia ayuda.

| Familia | Features | Pérdida C1–C4 [IC 95 %] | Relativa | C1 | C2 | C3 | C4 |
|---|---|---|---|---|---|---|---|
| texto | 1 | +0.0596 [+0.0559, +0.0634] | +13.6% | +0.0632 | +0.0545 | +0.0621 | +0.0586 |
| geografia | 4 | +0.0404 [+0.0368, +0.0436] | +8.8% | +0.0390 | +0.0362 | +0.0422 | +0.0441 |
| entidad | 4 | +0.0341 [+0.0310, +0.0371] | +7.4% | +0.0298 | +0.0306 | +0.0345 | +0.0415 |
| rubro | 7 | +0.0098 [+0.0078, +0.0118] | +2.0% | +0.0138 | +0.0094 | +0.0032 | +0.0129 |
| item | 8 | +0.0073 [+0.0056, +0.0089] | +1.5% | +0.0044 | +0.0049 | +0.0078 | +0.0120 |
| monto | 4 | +0.0071 [+0.0052, +0.0089] | +1.5% | +0.0103 | +0.0043 | +0.0031 | +0.0107 |
| actividad | 11 | +0.0049 [+0.0034, +0.0063] | +1.0% | +0.0066 | +0.0033 | +0.0028 | +0.0068 |
| mype | 3 | +0.0030 [+0.0017, +0.0044] | +0.6% | +0.0005 | +0.0052 | -0.0010 | +0.0074 |
| popularidad | 2 | +0.0025 [+0.0010, +0.0038] | +0.5% | +0.0026 | +0.0024 | +0.0008 | +0.0041 |

## M3: dos torres

Grilla en V:

| Parámetros | NDCG@10 en V |
|---|---|
| `{'dim': 32, 'dropout': 0.0}` | 0.2778 |
| `{'dim': 32, 'dropout': 0.2}` | 0.2415 |
| `{'dim': 64, 'dropout': 0.0}` | 0.2896 |
| `{'dim': 64, 'dropout': 0.2}` | 0.2657 |

Elegido: `{'dim': 64, 'dropout': 0.0}`.

### Criterio del ADR-007 (M3 frente a M2)

| Corte | M3 | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.2896 | 0.5016 | -0.2120 [-0.2212, -0.2018] | -42.3% | 6500 |
| C1 | 0.2601 | 0.4729 | -0.2129 [-0.2242, -0.2015] | -45.0% | 6500 |
| C2 | 0.2359 | 0.4517 | -0.2158 [-0.2262, -0.2058] | -47.8% | 6500 |
| C3 | 0.3295 | 0.5516 | -0.2221 [-0.2341, -0.2098] | -40.3% | 6500 |
| C4 | 0.2950 | 0.5131 | -0.2181 [-0.2285, -0.2072] | -42.5% | 6500 |
| C1–C4 | 0.2801 | 0.4973 | -0.2172 [-0.2232, -0.2110] | -43.7% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo de la diferencia en C1–C4: [-0.2232, -0.2110] → **no cumple**.
- Cambio en proveedores sin historial: +11.7% → **cumple**.
- Decisión: **no se adopta M3; se queda M2**.

Cobertura y concentración del top-10 (promedio de C1–C4):

| Modelo | cobertura@10 | gini_items@10 | gini_entidades@10 | top1pct_items@10 | diversidad@10 | novedad@10 |
|---|---|---|---|---|---|---|
| M3 | 0.777 | 0.655 | 0.754 | 0.113 | 0.549 | 0.378 |
| M2 | 0.857 | 0.594 | 0.766 | 0.100 | 0.516 | 0.260 |

## Sensibilidad de consorcios (ADR-005)

M2 con el historial calculado con la regla v2 (lo hecho en consorcio cuenta con peso 0.5) frente a M2 con la regla v1:

| Corte | M2 v2 | M2 v1 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C1 | 0.4787 | 0.4723 | +0.0063 [+0.0027, +0.0097] | +1.3% | 6500 |
| C2 | 0.4595 | 0.4542 | +0.0052 [+0.0015, +0.0090] | +1.2% | 6500 |
| C3 | 0.5637 | 0.5545 | +0.0092 [+0.0053, +0.0131] | +1.7% | 6500 |
| C4 | 0.5183 | 0.5093 | +0.0090 [+0.0056, +0.0127] | +1.8% | 6500 |
| C1–C4 | 0.5051 | 0.4976 | +0.0075 [+0.0056, +0.0093] | +1.5% | 26000 |
