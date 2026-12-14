# Segunda condicion de adopcion de M2: ningun segmento cae mas de 5 % (dictamen B3)

Cambio relativo de NDCG@10 de M2 frente a M1 por segmento *as-of*, con IC95 pareado por proveedor (bootstrap, B = 1000, semilla 0) sobre C1-C4. Fuente: `data/experimentos/{m2,baselines}/por_consulta.parquet` (reproduce el Cuadro 7). Seudonimizacion del actor por HMAC-SHA-256.

| Dimension | Segmento | Consultas | Prov. | M2 | M1 | Rel. | IC95 rel. | ¿Cae >5 %? |
|---|---|---|---|---|---|---|---|---|
| actividad | 1-4 | 3506 | 2617 | 0.4902 | 0.4232 | +15.83 % | [+13.53 %; +18.19 %] | no |
| actividad | 5-49 | 10784 | 5389 | 0.5460 | 0.4668 | +16.96 % | [+15.55 %; +18.34 %] | no |
| actividad | 50+ | 9859 | 2542 | 0.5377 | 0.4321 | +24.46 % | [+22.19 %; +26.58 %] | no |
| actividad | sin_historial | 1851 | 1586 | 0.0120 | 0.0031 | +293.37 % | [+127.40 %; +693.28 %] | no |
| region | lima_callao | 10354 | 3616 | 0.5296 | 0.4577 | +15.70 % | [+14.09 %; +17.20 %] | no |
| region | resto | 13795 | 6597 | 0.5382 | 0.4377 | +22.97 % | [+21.51 %; +24.52 %] | no |
| region | sin_historial | 1851 | 1586 | 0.0120 | 0.0031 | +293.37 % | [+127.40 %; +693.28 %] | no |
| mype_estado | acreditada | 7792 | 3170 | 0.5433 | 0.4542 | +19.62 % | [+17.74 %; +21.54 %] | no |
| mype_estado | no_mype_por_ventas | 1480 | 336 | 0.5877 | 0.4832 | +21.63 % | [+16.71 %; +27.49 %] | no |
| mype_estado | sin_informacion | 16728 | 8136 | 0.4679 | 0.3903 | +19.88 % | [+18.48 %; +21.42 %] | no |

**Veredicto de la 2a condicion de adopcion:** ningun segmento cae mas de 5 % (el limite inferior del IC relativo queda por encima de -5 % en todos), **se cumple**.

La regla usa el **limite inferior** del IC del cambio relativo: un segmento 'cae mas de 5 %' solo si, aun en el peor caso del remuestreo, M2 queda mas de 5 % por debajo de M1. Combinada con el contraste del umbral de H1 (`cuadro7_reconstruido.md`), completa la decision de adoptar M2.

Archivo por consulta con segmentos (sin identificadores directos): `docs/correccion/metricas_por_consulta_segmentos.csv` (26000 consultas).
