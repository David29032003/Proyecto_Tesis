# Aporte de las interacciones a NDCG@10 (dictamen E4)

Modelo **aditivo**: mismo objetivo (lambdarank), mismos datos, mismo optimizador y las mismas 44 caracteristicas que M2, pero con arboles de `num_leaves=2` (sin interacciones). La diferencia con M2, a igualdad de todo lo demas, estima el aporte de las interacciones. Bootstrap pareado por proveedor (B = 1000, semilla 0) sobre C1-C4.

| Corte | M1 | Aditivo (44 feat., sin inter.) | M2 (con inter.) | M2 − Aditivo | IC95 (M2 − Aditivo) |
|---|---|---|---|---|---|
| C1 | 0.3979 | 0.4424 | 0.4729 | +0.0305 | [+0.0260; +0.0352] |
| C2 | 0.3796 | 0.4198 | 0.4517 | +0.0319 | [+0.0274; +0.0363] |
| C3 | 0.4667 | 0.5222 | 0.5516 | +0.0293 | [+0.0244; +0.0344] |
| C4 | 0.4147 | 0.4805 | 0.5131 | +0.0326 | [+0.0280; +0.0372] |
| Global | 0.4147 | 0.4662 | 0.4973 | +0.0311 | [+0.0289; +0.0335] |

**Lectura:** el modelo aditivo con las 44 caracteristicas ya recupera buena parte de la ventaja de M2 sobre M1; las interacciones aportan un excedente de **+0.0311** NDCG@10 global (38 % de la ventaja de M2 sobre M1), positivo en los cuatro cortes. El aporte es real pero acotado: la mayor parte del desempeño de M2 viene de las caracteristicas, no de sus interacciones. Esto acota la conclusion 3 (no atribuir todo el salto a las interacciones).
