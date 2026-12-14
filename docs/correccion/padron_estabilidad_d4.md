# Estabilidad del departamento del padron SUNAT entre capturas (dictamen D4)

El arranque en frio con padron (H2 exploratoria) supone domicilio fiscal estable: el padron entra con
`valid_from = 2000-01-01` porque es un snapshot sin vigencias. Esta medicion acota ese supuesto comparando el
departamento por RUC entre dos capturas reales.

| | Valor |
|---|---|
| Captura registrada | 2026-11-12 (2,733,851 RUC con departamento) |
| Captura nueva | 2026-12-13 (2,746,739 RUC con departamento) |
| Dias entre capturas | 31 |
| RUC presentes en ambas | 2,730,778 |
| RUC que cambiaron de departamento | 1,030 |
| **Proporcion que cambio** | **0.038 %** en 31 dias |

**Lectura:** en 31 dias cambio de departamento el **0.038 %** de los RUC presentes en las dos capturas.
Es una cota mensual del costo del supuesto de domicilio estable que
usa M4 con el padron: el departamento del padron es muy estable, asi que tratar el snapshot como vigente desde
siempre introduce un error acotado y pequeno. Refuerza que H2 por padron sea **exploratoria** (el supuesto existe)
pero que su magnitud sea chica. Ninguna de las dos capturas expone RUC: solo se publica la proporcion agregada.
