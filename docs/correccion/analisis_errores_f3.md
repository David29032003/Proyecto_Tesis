# Cuadro 15: analisis de errores reproducible (dictamen F3)

Regla determinista: por grupo (mejora / empate / empeora segun Delta = NDCG@10 de M2 - M1) los 4 casos de mayor |Delta|, desempate por identificador protegido. Actor e item seudonimizados por HMAC-SHA-256. Universo: 26000 consultas de C1-C4 (mejora 9102, empate 13184, empeora 3714).

| Grupo | Corte | Lunes | Id prot. | Hist. | Cand. | Posit. | Pos.obs M1 | Pos.obs M2 | Δndcg | 5 caract. de mayor contribucion (SHAP) de M2 |
|---|---|---|---|---|---|---|---|---|---|---|
| mejora | C2 | 2025-10-20 | 003a11a5c36fda37 | si | 2453 | 1 | 13 | 1 | +1.0000 | x_texto_cos (+3.51); x_depto_share (+1.04); x_entidad_dias (+1.00); x_entidad_ganadas (+0.38); x_grupo_share (+0.33) |
| mejora | C1 | 2025-08-04 | 0076c097bbadd90d | si | 2240 | 1 | 45 | 1 | +1.0000 | x_texto_cos (+4.41); x_entidad_dias (+0.73); x_grupo_share (+0.46); i_entidad_ofertas_item (+0.21); i_familia (+0.17) |
| mejora | C4 | 2026-05-25 | 009fdf2b2b5686b2 | si | 2502 | 1 | 12 | 1 | +1.0000 | x_texto_cos (+4.86); x_depto_share (+1.19); x_cubso_n (+0.76); x_cubso_365 (+0.51); x_grupo_share (+0.39) |
| mejora | C2 | 2025-10-06 | 0492ae671d3be9da | si | 2405 | 1 | 14 | 1 | +1.0000 | x_depto_share (+1.63); x_entidad_dias (+1.13); x_texto_cos (+0.67); i_familia (+0.33); x_prov_share (+0.28) |
| empate | C1 | 2025-08-04 | 00082d0ef080b792 | si | 2240 | 1 | 14 | 19 | +0.0000 | x_texto_cos (+4.68); x_depto_share (+1.03); x_entidad_dias (+0.80); x_cubso_n (+0.54); x_entidad_ganadas (+0.45) |
| empate | C1 | 2025-08-11 | 00082d0ef080b792 | si | 2268 | 1 | 14 | 15 | +0.0000 | x_texto_cos (+4.67); x_depto_share (+1.04); x_entidad_dias (+0.80); x_cubso_n (+0.54); x_entidad_ganadas (+0.45) |
| empate | C3 | 2026-02-09 | 000c6ce1d28fd8a9 | si | 848 | 1 | 1 | 1 | +0.0000 | x_texto_cos (+4.18); x_depto_share (+1.17); x_entidad_dias (+0.83); x_entidad_ganadas (+0.34); x_prov_share (+0.29) |
| empate | C4 | 2026-03-30 | 000c6ce1d28fd8a9 | si | 2369 | 1 | 1 | 1 | +0.0000 | x_texto_cos (+2.99); x_entidad_dias (+1.37); x_depto_share (+1.13); x_entidad_ganadas (+0.43); x_grupo_share (+0.35) |
| empeora | C4 | 2026-03-23 | 1721bd4b7065aac3 | si | 2305 | 1 | 1 | 30 | -1.0000 | x_texto_cos (+3.59); x_monto_dif (-1.25); x_cubso_n (+0.75); pop_global (+0.50); x_depto_share (-0.49) |
| empeora | C3 | 2026-02-16 | 175da23cf9665040 | si | 1030 | 1 | 1 | 13 | -1.0000 | x_texto_cos (+4.87); x_depto_share (-0.50); x_grupo_share (+0.41); x_prov_share (-0.19); i_grupo_ofertas_item (-0.17) |
| empeora | C1 | 2025-08-18 | 1a83a2093736e756 | si | 2366 | 1 | 1 | 11 | -1.0000 | x_texto_cos (+4.88); x_cubso_n (+0.67); x_cubso_365 (+0.60); x_grupo_share (+0.44); x_depto_share (+0.32) |
| empeora | C2 | 2025-10-27 | 22745dfda87887c7 | si | 2362 | 1 | 1 | 12 | -1.0000 | x_texto_cos (+4.62); x_cubso_365 (+0.76); x_cubso_n (+0.68); x_monto_dif (-0.41); x_grupo_share (+0.40) |

## Histograma de Δ (NDCG@10 de M2 − M1) por consulta, C1-C4

| Rango de Δ | Consultas |
|---|---|
| [-1,-0.5) | 227 |
| [-0.5,-0.25) | 1243 |
| [-0.25,-0.05) | 1637 |
| [-0.05,0) | 607 |
| =0 | 13184 |
| (0,0.05] | 708 |
| (0.05,0.25] | 3032 |
| (0.25,0.5] | 3263 |
| (0.5,1] | 2099 |

Detalle trazable (top-10 de M1 y M2 por caso, items seudonimizados): `docs/correccion/casos_trazables_f3.csv`.

Lectura: la masa de consultas esta en `=0` (sin positivo recuperable en el top por ninguno de los dos) y en mejoras pequenas (0, 0.05]; las mejoras y caidas grandes son pocas y trazables caso a caso con la columna SHAP, que muestra en que caracteristica se apoyo M2 en cada oferta observada.
