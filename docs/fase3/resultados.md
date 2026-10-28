# Fase 3: resultados de M2, ablación y M3

Generado con `make reporte` (commit `6964042`, oro `20261028T135226`). Protocolo y criterios: ADR-010.

## M2: LightGBM con LambdaRank

Grilla en V:

| Parámetros | NDCG@10 en V | Árboles |
|---|---|---|
| `{'num_leaves': 31, 'min_data_in_leaf': 50}` | 0.4949 | 132 |
| `{'num_leaves': 31, 'min_data_in_leaf': 200}` | 0.5003 | 263 |
| `{'num_leaves': 63, 'min_data_in_leaf': 50}` | 0.5016 | 199 |
| `{'num_leaves': 63, 'min_data_in_leaf': 200}` | 0.4994 | 274 |

Elegido: `{'num_leaves': 63, 'min_data_in_leaf': 50}`.

Entrenamiento por corte:

| Corte | Consultas | Filas | Positivos | Árboles |
|---|---|---|---|---|
| V | 18565 | 1881993 | 37712 | 199 |
| C1 | 18523 | 1875296 | 37130 | 288 |
| C2 | 18550 | 1877856 | 36022 | 241 |
| C3 | 18581 | 1886505 | 35156 | 236 |
| C4 | 18576 | 1887112 | 33937 | 224 |

### Criterio de la Fase 3 (M2 frente a B)

| Corte | M2 | M1 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.5016 | 0.4221 | +0.0795 [+0.0724, +0.0867] | +18.8% | 6500 |
| C1 | 0.4723 | 0.3979 | +0.0744 [+0.0672, +0.0810] | +18.7% | 6500 |
| C2 | 0.4542 | 0.3796 | +0.0746 [+0.0677, +0.0814] | +19.6% | 6500 |
| C3 | 0.5545 | 0.4667 | +0.0878 [+0.0793, +0.0960] | +18.8% | 6500 |
| C4 | 0.5093 | 0.4147 | +0.0946 [+0.0872, +0.1024] | +22.8% | 6500 |
| C1–C4 | 0.4976 | 0.4147 | +0.0829 [+0.0791, +0.0869] | +20.0% | 26000 |

- Cortes de prueba donde M2 gana con el intervalo por encima de 0: C1, C2, C3, C4 → condición de cortes: **cumple**.
- Segmentos con caída mayor a 5 %: ninguno → condición de segmentos: **cumple**.
- Decisión: **se adopta M2**.

Por segmento (C1–C4):

| Segmento | Consultas | M2 | M1 | Relativa |
|---|---|---|---|---|
| con_historial=False | 1851 | 0.0122 | 0.0031 | +298.9% |
| con_historial=True | 24149 | 0.5348 | 0.4463 | +19.8% |
| actividad=1-4 | 3506 | 0.4909 | 0.4232 | +16.0% |
| actividad=5-49 | 10784 | 0.5476 | 0.4668 | +17.3% |
| actividad=50+ | 9859 | 0.5364 | 0.4321 | +24.2% |
| actividad=sin_historial | 1851 | 0.0122 | 0.0031 | +298.9% |
| mype_estado=acreditada | 7792 | 0.5430 | 0.4542 | +19.5% |
| mype_estado=no_mype_por_ventas | 1480 | 0.5910 | 0.4832 | +22.3% |
| mype_estado=sin_informacion | 16728 | 0.4682 | 0.3903 | +20.0% |
| region=lima_callao | 10354 | 0.5301 | 0.4577 | +15.8% |
| region=resto | 13795 | 0.5383 | 0.4377 | +23.0% |
| region=sin_historial | 1851 | 0.0122 | 0.0031 | +298.9% |

Todas las métricas (C1–C4 juntos):

| Modelo | ndcg@10 | precision@10 | recall@10 | hitrate@10 | map@10 | ndcg_gano@10 | ndcg@5 | ndcg@20 |
|---|---|---|---|---|---|---|---|---|
| M2 | 0.4976 | 0.1061 | 0.6471 | 0.7102 | 0.4294 | 0.4943 | 0.4612 | 0.5238 |
| M1 | 0.4147 | 0.0900 | 0.5547 | 0.6258 | 0.3501 | 0.4115 | 0.3806 | 0.4430 |

Cobertura y concentración del top-10 (promedio de C1–C4):

| Modelo | cobertura@10 | gini_items@10 | gini_entidades@10 | top1pct_items@10 | diversidad@10 | novedad@10 |
|---|---|---|---|---|---|---|
| M2 | 0.857 | 0.594 | 0.764 | 0.099 | 0.517 | 0.260 |
| M1 | 0.826 | 0.632 | 0.757 | 0.124 | 0.373 | 0.198 |

Importancia (ganancia promedio en C1–C4, las 15 primeras):

| Feature | Parte de la ganancia |
|---|---|
| `x_texto_cos` | 57.3% |
| `x_depto_share` | 11.1% |
| `x_grupo_share` | 6.2% |
| `x_entidad_dias` | 3.1% |
| `x_entidad_n` | 1.5% |
| `x_grupo_n` | 1.4% |
| `p_log_ofertas` | 1.2% |
| `x_monto_dif` | 1.2% |
| `i_familia` | 1.1% |
| `p_frac_bienes` | 1.1% |
| `i_grupo_ofertas_item` | 1.1% |
| `x_prov_share` | 1.1% |
| `i_log_monto` | 1.0% |
| `i_entidad_ofertas_item` | 1.0% |
| `x_depto_principal` | 0.9% |

## Ablación (H-03)

Pérdida de NDCG@10 al quitar cada familia (M2 completo menos M2 sin la familia). Positivo = la familia ayuda.

| Familia | Features | Pérdida C1–C4 [IC 95 %] | Relativa | C1 | C2 | C3 | C4 |
|---|---|---|---|---|---|---|---|
| texto | 1 | +0.0624 [+0.0591, +0.0661] | +14.3% | +0.0712 | +0.0630 | +0.0635 | +0.0521 |
| geografia | 4 | +0.0421 [+0.0384, +0.0454] | +9.2% | +0.0400 | +0.0347 | +0.0440 | +0.0496 |
| entidad | 4 | +0.0361 [+0.0330, +0.0391] | +7.8% | +0.0304 | +0.0392 | +0.0366 | +0.0380 |
| rubro | 7 | +0.0136 [+0.0116, +0.0158] | +2.8% | +0.0138 | +0.0174 | +0.0079 | +0.0151 |
| item | 8 | +0.0091 [+0.0075, +0.0110] | +1.9% | +0.0118 | +0.0069 | +0.0111 | +0.0068 |
| monto | 4 | +0.0091 [+0.0074, +0.0109] | +1.9% | +0.0108 | +0.0127 | +0.0086 | +0.0043 |
| actividad | 11 | +0.0079 [+0.0064, +0.0095] | +1.6% | +0.0064 | +0.0136 | +0.0038 | +0.0080 |
| mype | 3 | +0.0025 [+0.0010, +0.0039] | +0.5% | +0.0036 | +0.0013 | +0.0059 | -0.0008 |
| popularidad | 2 | +0.0015 [+0.0001, +0.0030] | +0.3% | +0.0032 | +0.0028 | -0.0009 | +0.0009 |

## M3: dos torres

Grilla en V:

| Parámetros | NDCG@10 en V |
|---|---|
| `{'dim': 32, 'dropout': 0.0}` | 0.2817 |
| `{'dim': 32, 'dropout': 0.2}` | 0.2462 |
| `{'dim': 64, 'dropout': 0.0}` | 0.2893 |
| `{'dim': 64, 'dropout': 0.2}` | 0.2646 |

Elegido: `{'dim': 64, 'dropout': 0.0}`.

### Criterio del ADR-007 (M3 frente a M2)

| Corte | M3 | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.2893 | 0.5016 | -0.2123 [-0.2220, -0.2018] | -42.3% | 6500 |
| C1 | 0.2539 | 0.4723 | -0.2185 [-0.2287, -0.2066] | -46.2% | 6500 |
| C2 | 0.2433 | 0.4542 | -0.2110 [-0.2219, -0.2012] | -46.4% | 6500 |
| C3 | 0.3307 | 0.5545 | -0.2238 [-0.2362, -0.2114] | -40.4% | 6500 |
| C4 | 0.3006 | 0.5093 | -0.2087 [-0.2199, -0.1967] | -41.0% | 6500 |
| C1–C4 | 0.2821 | 0.4976 | -0.2155 [-0.2215, -0.2096] | -43.3% | 26000 |

- Cortes con mejora de 5 % o más: ninguno → **no cumple**.
- Intervalo de la diferencia en C1–C4: [-0.2215, -0.2096] → **no cumple**.
- Cambio en proveedores sin historial: +19.5% → **cumple**.
- Decisión: **no se adopta M3; se queda M2**.

Cobertura y concentración del top-10 (promedio de C1–C4):

| Modelo | cobertura@10 | gini_items@10 | gini_entidades@10 | top1pct_items@10 | diversidad@10 | novedad@10 |
|---|---|---|---|---|---|---|
| M3 | 0.775 | 0.656 | 0.755 | 0.117 | 0.545 | 0.377 |
| M2 | 0.857 | 0.594 | 0.764 | 0.099 | 0.517 | 0.260 |

## Sensibilidad de consorcios (ADR-005)

M2 con el historial calculado con la regla v2 (lo hecho en consorcio cuenta con peso 0.5) frente a M2 con la regla v1:

| Corte | M2 v2 | M2 v1 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C1 | 0.4787 | 0.4723 | +0.0063 [+0.0027, +0.0097] | +1.3% | 6500 |
| C2 | 0.4595 | 0.4542 | +0.0052 [+0.0015, +0.0090] | +1.2% | 6500 |
| C3 | 0.5637 | 0.5545 | +0.0092 [+0.0053, +0.0131] | +1.7% | 6500 |
| C4 | 0.5183 | 0.5093 | +0.0090 [+0.0056, +0.0127] | +1.8% | 6500 |
| C1–C4 | 0.5051 | 0.4976 | +0.0075 [+0.0056, +0.0093] | +1.5% | 26000 |
