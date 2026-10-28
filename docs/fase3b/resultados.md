# Fase 3b: prueba de fuga, decisión diaria y arranque en frío

Generado con `make reporte` (commit `6964042`, oro `20261028T135226`). Pre-registro: ADR-011.

## Estudio 1: prueba de permutación sobre M2

### 1.1 Etiquetas barajadas

Se baraja qué candidato lleva el 1 dentro de cada consulta de entrenamiento y se reentrena M2 con los mismos hiperparámetros. Si quedara por encima del azar, alguna feature traería la etiqueta adentro.

| Corte | M2 barajado | aleatorio | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.0017 | 0.0023 | -0.0006 [-0.0017, +0.0004] | -25.4% | 6500 |
| C1 | 0.0040 | 0.0037 | +0.0003 [-0.0014, +0.0019] | +8.0% | 6500 |
| C2 | 0.0027 | 0.0028 | -0.0001 [-0.0014, +0.0012] | -2.4% | 6500 |
| C3 | 0.0062 | 0.0034 | +0.0027 [+0.0010, +0.0045] | +79.0% | 6500 |
| C4 | 0.0032 | 0.0020 | +0.0011 [+0.0000, +0.0024] | +56.5% | 6500 |
| C1–C4 | 0.0040 | 0.0030 | +0.0010 [+0.0002, +0.0018] | +34.2% | 26000 |

- M2 de verdad saca 0.4976 en C1–C4, así que con las etiquetas barajadas se queda en el 0.8% de su valor.
- Cortes de prueba donde el barajado gana al azar con el intervalo por encima de 0: C3, C4 → criterio del ADR-011: **no cumple**.
- Contra M0, que solo mira popularidad: 0.0003 [-0.0006, 0.0012]. Es la comparación que dice con qué se queda el modelo cuando le sacan las etiquetas; no estaba en el pre-registro.
- Árboles que usó cada corte con etiquetas barajadas: V 1, C1 12, C2 13, C3 24, C4 16.

### 1.2 Una feature sola

NDCG@10 en V ordenando con una sola feature, en la dirección que más le conviene. El umbral de revisión es 0.30.

| Feature | Dirección | NDCG@10 en V |
|---|---|---|
| `x_texto_cos` | mayor primero | 0.3310 |
| `x_cubso_n` | mayor primero | 0.1890 |
| `x_entidad_n` | mayor primero | 0.1539 |
| `x_entidad_dias` | menor primero | 0.1513 |
| `x_cubso_365` | mayor primero | 0.1451 |
| `x_entidad_ganadas` | mayor primero | 0.1246 |
| `x_entidad_365` | mayor primero | 0.1218 |
| `x_grupo_n` | mayor primero | 0.0772 |
| `x_grupo_share` | mayor primero | 0.0772 |
| `x_grupo_365` | mayor primero | 0.0702 |
| `x_grupo_dias` | menor primero | 0.0669 |
| `x_grupo_ganadas` | mayor primero | 0.0660 |

- Features distintas de `x_texto_cos` que pasan el umbral: ninguna.

### 1.3 Permutar cada familia

Se baraja cada familia entre las filas del lunes y se vuelve a puntuar con el M2 ya entrenado, en 4 lunes de cada corte. No reentrena nada, así que mide algo distinto que la ablación.

| Familia | Pérdida al permutar | Pérdida en la ablación |
|---|---|---|
| texto | +0.3402 | +0.0624 |
| geografia | +0.1123 | +0.0421 |
| entidad | +0.0619 | +0.0361 |
| monto | +0.0257 | +0.0091 |
| rubro | +0.0240 | +0.0136 |
| item | +0.0234 | +0.0091 |
| actividad | +0.0220 | +0.0079 |
| popularidad | +0.0134 | +0.0015 |
| mype | +0.0004 | +0.0025 |

- Correlación de orden (Spearman) entre las dos columnas: **0.93**.

## Estudio 2: piloto de decisión diaria

Corte C1 con 39 fechas de decisión (el lunes más 2 días por semana) en vez de 13. Se evalúan los mismos M1 y M2 ya congelados, sin reentrenar.

### 2.1 Cobertura de las ofertas

| Frecuencia | Ofertas alcanzadas |
|---|---|
| Un lunes por semana | 67.2% |
| Tres fechas por semana | 82.2% |

Sobre 36 464 ofertas a ítems abiertos en la ventana del piloto.

### 2.2 NDCG@10 según el día de la decisión

| Modelo | Fechas lunes | Otras fechas |
|---|---|---|
| M1 | 0.3979 [0.3870, 0.4099] | 0.3986 [0.3895, 0.4085] |
| M2 | 0.4723 [0.4607, 0.4842] | 0.4774 [0.4674, 0.4877] |

### 2.3 Consultas con un positivo de ventana corta

Son las consultas en que el proveedor ofertó a un ítem que nunca está abierto un lunes, es decir el que la frecuencia semanal no llega a mostrar nunca.

| Modelo | Consultas | Con positivo de ventana corta | Resto |
|---|---|---|---|
| M1 | 471 | 0.4303 [0.3912, 0.4702] | 0.3976 [0.3887, 0.4069] |
| M2 | 471 | 0.5304 [0.4919, 0.5681] | 0.4744 [0.4647, 0.4840] |

## Estudio 3: M4, arranque en frío

Grilla en V, medida solo en las consultas sin historial:

| Entrena con | Parámetros | NDCG@10 en V sin historial | Consultas | Árboles |
|---|---|---|---|---|
| todas | `{'num_leaves': 15, 'min_data_in_leaf': 50}` | 0.0211 | 18565 | 279 |
| todas | `{'num_leaves': 15, 'min_data_in_leaf': 200}` | 0.0178 | 18565 | 64 |
| todas | `{'num_leaves': 31, 'min_data_in_leaf': 50}` | 0.0200 | 18565 | 154 |
| todas | `{'num_leaves': 31, 'min_data_in_leaf': 200}` | 0.0167 | 18565 | 143 |
| solo_frio | `{'num_leaves': 15, 'min_data_in_leaf': 50}` | 0.0199 | 1676 | 62 |
| solo_frio | `{'num_leaves': 15, 'min_data_in_leaf': 200}` | 0.0172 | 1676 | 59 |
| solo_frio | `{'num_leaves': 31, 'min_data_in_leaf': 50}` | 0.0229 | 1676 | 114 |
| solo_frio | `{'num_leaves': 31, 'min_data_in_leaf': 200}` | 0.0244 | 1676 | 118 |

Elegido: entrena con **solo_frio**, `{'num_leaves': 31, 'min_data_in_leaf': 200}`.

### Criterio del ADR-011 (se decide en C5)

El enrutador manda las consultas sin historial a M4 y el resto a M2. Las etiquetas de este corte están incompletas, así que solo sirve para comparar los dos modelos sobre las mismas consultas.

| Corte | M4 | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C5 | 0.0192 | 0.0123 | +0.0069 [-0.0045, +0.0187] | +56.0% | 311 |

Y sobre todas las consultas del corte, para ver que el enrutador no rompa nada:

| Corte | enrutador | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C5 | 0.5336 | 0.5331 | +0.0005 [-0.0003, +0.0014] | +0.1% | 4500 |

- Gana en las consultas sin historial con el intervalo por encima de 0: **no cumple**.
- No baja el NDCG@10 global: **cumple**.
- Decisión: **no se adopta M4; se queda M2 solo**.

### C1–C4 (exploratorio)

No deciden nada: la feature `f_depto_remype` se diseñó mirando una estadística descriptiva de estos mismos cortes (ADR-011).

| Corte | M4 | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C1–C4 | 0.0188 | 0.0122 | +0.0066 [+0.0020, +0.0118] | +54.2% | 1851 |

| Corte | enrutador | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C1–C4 | 0.4981 | 0.4976 | +0.0005 [+0.0001, +0.0008] | +0.1% | 26000 |

### Partido por acreditación REMYPE (análisis posterior)

No estaba en el ADR-011: se mira después de ver que el criterio no se cumplió. `f_depto_remype` solo existe para los proveedores con acreditación anterior a su lunes, así que la pregunta es qué pasa en cada lado.

| Corte | Con REMYPE | Consultas | M4 | M2 | Diferencia [IC 95 %] |
|---|---|---|---|---|---|
| C5 | no | 289 | 0.0118 | 0.0126 | -0.0008 [-0.0107, +0.0098] |
| C5 | sí | 22 | 0.1170 | 0.0084 | +0.1086 [+0.0291, +0.2176] |
| C1–C4 | no | 1701 | 0.0138 | 0.0127 | +0.0011 [-0.0032, +0.0056] |
| C1–C4 | sí | 150 | 0.0759 | 0.0068 | +0.0691 [+0.0365, +0.1024] |
