# Fase 3b: prueba de fuga, decisión diaria y arranque en frío

Generado con `make reporte` (commit `7aa8768`, oro `20261204T212329`). Pre-registro: ADR-011.

## Estudio 1: prueba de permutación sobre M2

### 1.1 Etiquetas barajadas

Se baraja qué candidato lleva el 1 dentro de cada consulta de entrenamiento y se reentrena M2 con los mismos hiperparámetros. Si quedara por encima del azar, alguna feature traería la etiqueta adentro.

| Corte | M2 barajado | aleatorio | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| V | 0.0036 | 0.0023 | +0.0013 [-0.0001, +0.0028] | +55.7% | 6500 |
| C1 | 0.0101 | 0.0037 | +0.0064 [+0.0042, +0.0086] | +170.8% | 6500 |
| C2 | 0.0030 | 0.0028 | +0.0002 [-0.0010, +0.0015] | +8.5% | 6500 |
| C3 | 0.0041 | 0.0034 | +0.0007 [-0.0008, +0.0023] | +19.3% | 6500 |
| C4 | 0.0057 | 0.0020 | +0.0036 [+0.0022, +0.0051] | +181.0% | 6500 |
| C1–C4 | 0.0057 | 0.0030 | +0.0027 [+0.0018, +0.0035] | +91.4% | 26000 |

- M2 de verdad saca 0.4973 en C1–C4, así que con las etiquetas barajadas se queda en el 1.1% de su valor.
- Cortes de prueba donde el barajado gana al azar con el intervalo por encima de 0: C1, C4 → criterio del ADR-011: **no cumple**.
- Contra M0, que solo mira popularidad: 0.0020 [0.0010, 0.0029]. Es la comparación que dice con qué se queda el modelo cuando le sacan las etiquetas; no estaba en el pre-registro.
- Árboles que usó cada corte con etiquetas barajadas: V 7, C1 58, C2 4, C3 18, C4 22.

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
| texto | +0.3439 | +0.0596 |
| geografia | +0.1145 | +0.0404 |
| entidad | +0.0612 | +0.0341 |
| monto | +0.0261 | +0.0071 |
| rubro | +0.0242 | +0.0098 |
| item | +0.0234 | +0.0073 |
| actividad | +0.0222 | +0.0049 |
| popularidad | +0.0130 | +0.0025 |
| mype | +0.0005 | +0.0030 |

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
| M2 | 0.4729 [0.4608, 0.4849] | 0.4775 [0.4672, 0.4876] |

### 2.3 Consultas con un positivo de ventana corta

Son las consultas en que el proveedor ofertó a un ítem que nunca está abierto un lunes, es decir el que la frecuencia semanal no llega a mostrar nunca.

| Modelo | Consultas | Con positivo de ventana corta | Resto |
|---|---|---|---|
| M1 | 471 | 0.4303 [0.3912, 0.4702] | 0.3976 [0.3887, 0.4069] |
| M2 | 471 | 0.5320 [0.4954, 0.5700] | 0.4746 [0.4653, 0.4841] |

## Estudio 3: M4, arranque en frío

Grilla en V, medida solo en las consultas sin historial:

| Entrena con | Parámetros | NDCG@10 en V sin historial | Consultas | Árboles |
|---|---|---|---|---|
| todas | `{'num_leaves': 15, 'min_data_in_leaf': 50}` | 0.0624 | 18600 | 159 |
| todas | `{'num_leaves': 15, 'min_data_in_leaf': 200}` | 0.0623 | 18600 | 263 |
| todas | `{'num_leaves': 31, 'min_data_in_leaf': 50}` | 0.0552 | 18600 | 33 |
| todas | `{'num_leaves': 31, 'min_data_in_leaf': 200}` | 0.0479 | 18600 | 72 |
| solo_frio | `{'num_leaves': 15, 'min_data_in_leaf': 50}` | 0.0617 | 1678 | 101 |
| solo_frio | `{'num_leaves': 15, 'min_data_in_leaf': 200}` | 0.0699 | 1678 | 34 |
| solo_frio | `{'num_leaves': 31, 'min_data_in_leaf': 50}` | 0.0694 | 1678 | 89 |
| solo_frio | `{'num_leaves': 31, 'min_data_in_leaf': 200}` | 0.0652 | 1678 | 24 |

Elegido: entrena con **solo_frio**, `{'num_leaves': 15, 'min_data_in_leaf': 200}`.

### Criterio del ADR-011 (se decide en C5)

El enrutador manda las consultas sin historial a M4 y el resto a M2. Las etiquetas de este corte están incompletas, así que solo sirve para comparar los dos modelos sobre las mismas consultas.

| Corte | M4 | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C5 | 0.0979 | 0.0142 | +0.0837 [+0.0560, +0.1146] | +589.1% | 311 |

Y sobre todas las consultas del corte, para ver que el enrutador no rompa nada:

| Corte | enrutador | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C5 | 0.5377 | 0.5319 | +0.0058 [+0.0038, +0.0079] | +1.1% | 4500 |

- Gana en las consultas sin historial con el intervalo por encima de 0: **cumple**.
- No baja el NDCG@10 global: **cumple**.
- Decisión: **se adopta el enrutador M2 + M4**.

### C1–C4 (exploratorio)

No deciden nada: la feature `f_depto_remype` se diseñó mirando una estadística descriptiva de estos mismos cortes (ADR-011).

| Corte | M4 | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C1–C4 | 0.0644 | 0.0120 | +0.0524 [+0.0440, +0.0608] | +435.3% | 1851 |

| Corte | enrutador | M2 | Diferencia [IC 95 %] | Relativa | Consultas |
|---|---|---|---|---|---|
| C1–C4 | 0.5010 | 0.4973 | +0.0037 [+0.0031, +0.0044] | +0.7% | 26000 |

### Partido por acreditación REMYPE (análisis posterior)

No estaba en el ADR-011: se mira después de ver que el criterio no se cumplió. `f_depto_remype` solo existe para los proveedores con acreditación anterior a su lunes, así que la pregunta es qué pasa en cada lado.

| Corte | Con REMYPE | Consultas | M4 | M2 | Diferencia [IC 95 %] |
|---|---|---|---|---|---|
| C5 | no | 289 | 0.0995 | 0.0140 | +0.0855 [+0.0570, +0.1181] |
| C5 | sí | 22 | 0.0768 | 0.0172 | +0.0596 [+0.0000, +0.1296] |
| C1–C4 | no | 1701 | 0.0624 | 0.0121 | +0.0504 [+0.0411, +0.0602] |
| C1–C4 | sí | 150 | 0.0864 | 0.0116 | +0.0748 [+0.0425, +0.1138] |
