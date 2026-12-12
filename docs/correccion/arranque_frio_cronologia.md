# Punto 4 del dictamen: arranque en frío, las dos corridas sobre C5 y la región

Fecha: 2026-12-05. Reconstruye la cronología de las corridas de M4 sobre el corte de confirmación C5, delimita
qué parte es exploratoria, y valida que la ventaja del modelo geográfico es específica comparándola con líneas
base simples sobre los mismos candidatos. Todas las consultas frías de C5 son 311 (261 proveedores).

## Cronología de las corridas sobre C5

| # | Fase / commit | Fuente de la región | M4 | M2 | Diferencia [IC 95 %] | Decisión |
|---|---|---|---|---|---|---|
| 1 | Fase 3b, `4559158` (28-oct-2026) | REMYPE | 0.0192 | 0.0123 | +0.0069 [−0.0045, +0.0187] | **no alcanza** (IC incluye 0) |
| 2 | Fase 6 | REMYPE + padrón SUNAT | 0.0889 | 0.0123 | +0.0766 [+0.0541, +0.1023] | adoptado |
| 3 | Corrección E3 (dic-2026) | REMYPE + padrón, muestra as-of `c` | 0.0979 | 0.0142 | +0.0837 [+0.0560, +0.1146] | adoptado |

- **Corrida 1** (solo REMYPE): el reporte del 28 de octubre la registró como negativa; la cobertura de REMYPE en
  las consultas frías es 7 %, el efecto quedaba diluido y el intervalo cruzaba 0.
- **Corrida 2** (se agrega el padrón): sube la cobertura al 69 % y el intervalo se separa de 0. Aquí se adoptó M4.
- **Corrida 3** (esta corrección): misma configuración pero con la muestra de entrenamiento elegida as-of el límite
  del corte (punto 1). El resultado no cambia la decisión; la ventaja absoluta es incluso un poco mayor.

La mejora relativa publicada (+621 %, ahora +589 %) tiene como referencia un NDCG de M2 de apenas 0.0142, así que
se reporta **siempre junto a la diferencia absoluta (+0.0837)**, que es la cifra honesta.

## Qué es exploratorio y por qué

El padrón se capturó el **2026-11-12**; las decisiones de C5 son de **junio y julio de 2026**. En el código el
padrón entra con `VALID_FROM = 2000-01-01` (es un snapshot sin vigencias), lo que permite que el filtro as-of lo
acepte, pero **no establece qué domicilio conocía el sistema en junio**. Es un supuesto, no un dato verificable en
la fecha de decisión.

El supuesto está medido (`pipelines/padron_sunat.py --valida`): el departamento del padrón coincide con el del
REMYPE en el 90.5 % de los 28 555 actores compartidos, y la coincidencia no cae con la antigüedad de la
acreditación. El domicilio fiscal es estable, así que el supuesto es razonable y un dato desactualizado solo
mete ruido (sesga contra M4). Pero "razonable y medido" no es "verificable en la fecha", así que **la corrida con
padrón se reporta como exploratoria**.

### De dónde viene la ventaja: procedencia de la región (C5 frío)

| Procedencia de la región | Consultas | M4 NDCG@10 |
|---|---|---|
| REMYPE / onboarding (con fecha, verificable) | 22 | 0.0768 |
| Solo padrón (snapshot, no verificable en la fecha) | 193 | 0.1403 |
| Sin región | 96 | 0.0175 (≈ M2) |

El grueso de la ventaja está en las 193 consultas cuya región viene **solo del padrón** (62 % de las frías), que
es justamente la parte exploratoria. Con región verificable (REMYPE/onboarding) M4 también mejora (0.0768 sobre
~0.014 de M2), pero son 22 consultas. Sin región, M4 ≈ M2. Esto delimita con claridad qué sostiene el número.

La vía verificable en producción es el **onboarding** (el proveedor declara su región al registrarse, con fecha),
que el servicio ya implementa; el padrón sirve para medir el techo del efecto, no como dato de decisión en línea.

## La ventaja es específica del modelo (comparación con líneas base)

Para separar "el modelo aporta" de "basta con mirar el departamento", se ordenaron las mismas 311 consultas frías
con cinco criterios y se midió NDCG@10 (intervalo bootstrap por proveedor, pareado):

| Ranking | NDCG@10 | vs M2 [IC 95 %] |
|---|---|---|
| M2 (piso, sin señal de región útil) | 0.0142 | — |
| M4 sin región (quita `f_depto_declarado`) | 0.0162 | ≈ 0 (de la ablación) |
| Popularidad regional | 0.0024 | **−0.0119 [−0.0239, −0.0016]** |
| Coincidencia simple (ítem en el departamento declarado) | 0.0642 | +0.0500 [+0.0309, +0.0731] |
| **M4** (modelo con región) | **0.0979** | **+0.0837 [+0.0560, +0.1146]** |

Y la comparación que de verdad responde la observación —**M4 contra la coincidencia simple**—:

> M4 vs coincidencia simple: **+0.0337 [+0.0060, +0.0608]** (el intervalo excluye 0).

Lecturas:

- **La coincidencia simple ya explica buena parte**: ordenar primero los ítems del departamento declarado sube de
  0.0142 a 0.0642. Es decir, la mitad larga del efecto es "recomienda lo de tu departamento".
- **Pero M4 le gana a la coincidencia simple, con el intervalo por encima de 0.** El modelo aporta algo propio
  sobre el match crudo: combina la región con las features del ítem (rubro, competencia, MYPE). La ventaja es
  específica del modelo, no solo del dato de región.
- **La popularidad regional no sirve**: queda por debajo de M2. Saber qué rubros se demandan en la región no
  ayuda a ordenar; lo que ayuda es la coincidencia de departamento del ítem concreto.
- **M4 sin región colapsa a M2**: confirma que la región es la única columna que mueve la aguja.

## Las dos miradas a C5 y la columna descartada

C5 se miró dos veces (negativa en la Fase 3b, positiva en la Fase 6). Se reportó el intervalo corregido por
multiplicidad (Bonferroni), que sigue excluyendo 0 incluso al 99 %. También se descartó una columna
(`f_pop_depto_item`) después de ver su ablación: no estaba pre-registrada, se midió (no aportaba) y se sacó, con
lo que M4 quedó con las dos columnas del ADR-011. Se declara de entrada: la corrección por multiplicidad atiende
la segunda mirada, pero **no** recupera las vigencias del padrón ni elimina que esa columna se evaluó antes de
descartarla. Por eso el conjunto se presenta como exploratorio.

## Qué se ajusta en el manuscrito

- La corrida de M4 con padrón se presenta como **exploratoria**: mide el techo del efecto de la región, con el
  supuesto temporal del snapshot declarado y medido.
- Se reporta la **diferencia absoluta (+0.0837)** junto a la relativa (+589 %), no la relativa sola.
- Se agrega la **tabla de líneas base** (coincidencia simple, popularidad regional, M4 sin región) para mostrar
  que la ventaja de M4 es específica (le gana a la coincidencia simple con IC que excluye 0).
- Se agrega la **procedencia de la región** para delimitar que el grueso del efecto viene del padrón, y que la vía
  verificable en línea es el onboarding.

## Reproducir

Modelos: `data/experimentos/frio/modelo_m4_C5.txt`, `modelo_m2_C5.txt`. Región: `ml/frio.py` (tabla `rm`, tres
fuentes). Las líneas base y la procedencia se calculan sobre `data/gold/features/confirmacion/` (consultas frías)
con la demanda regional tomada de `data/gold/interacciones.parquet` as-of cada lunes. La ablación de
`f_depto_declarado` está en `data/experimentos/frio/resumen.json`.
