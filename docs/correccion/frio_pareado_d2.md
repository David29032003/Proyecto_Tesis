# C5 frio pareado por procedencia de la region (dictamen D2)

Consultas frias de C5 (sin historial): **311** en 9 lunes, 261 proveedores. NDCG@10 pareado de M2 y M4 y su diferencia por procedencia de la region, con IC95 pareado por proveedor (bootstrap, B=1000). Archivo por consulta (seudonimizado): `docs/correccion/frio_pareado_c5.csv`.

| Procedencia de la region | Consultas | Prov. | M2 | M4 | M4 − M2 | IC95 (M4 − M2) |
|---|---|---|---|---|---|---|
| remype | 22 | 19 | 0.0172 | 0.0768 | +0.0596 | [+0.0000; +0.1296] |
| onboarding | 0 | 0 | — | — | — | — |
| solo_sunat | 193 | 161 | 0.0171 | 0.1403 | +0.1232 | [+0.0837; +0.1669] |
| sin_region | 96 | 81 | 0.0078 | 0.0175 | +0.0097 | [-0.0094; +0.0365] |
| **todas** | 311 | 261 | 0.0142 | 0.0979 | +0.0837 | [+0.0560; +0.1146] |

Lectura: con tan pocas consultas frias por procedencia el IC es muy amplio (lo anticipa el dictamen), asi que la comparacion es **trazable pero no concluyente**. El onboarding del servicio aun no aporta regiones (0 registros), de modo que la region viene de REMYPE o del padron SUNAT.

Pendiente (requiere re-correr `make frio`): agregar al CSV los comparadores M4-sin-region, coincidencia simple y popularidad regional por consulta; hoy solo M2 y M4 estan materializados por consulta.
