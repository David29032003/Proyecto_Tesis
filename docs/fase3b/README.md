# Fase 3b: prueba de fuga, decisión diaria y arranque en frío

Fecha: 2026-10-28. No es una fase de la hoja de ruta del informe: son los tres pendientes que dejaron las Fases 2 y 3, hechos antes de pasar a la Fase 4. El pre-registro está en el ADR-011 (commit `6964042`), escrito y guardado antes de correr nada.

Nada de esto cambia M2 ni los resultados de las Fases 2 y 3. Lo primero que se hizo fue volver a correr `baselines` y `m2` con la capa oro nueva: los 2 357 valores de sus dos `resumen.json` salieron idénticos, sin una sola diferencia.

## Cómo correrlo

```
make oro           ahora incluye el corte C5 y las fechas del piloto (~4 min)
make features      277 archivos: 65 evaluación, 9 confirmación, 39 diario, 164 entrenamiento (~11 min)
make permutacion   prueba de fuga sobre M2 (~20 min)
make diario        piloto de decisión diaria en C1 (~5 min)
make frio          M4 y enrutador para proveedores sin historial (~25 min)
make reporte       docs/fase3b/resultados.md
```

## Lo que se agregó al protocolo

| Rol | Fechas | Para qué |
|---|---|---|
| `evaluacion` | los 65 lunes de V y C1–C4 | lo de siempre, sin cambios |
| `confirmacion` | 9 lunes, 2026-06-01 a 2026-07-27 | corte C5, dentro del periodo en embargo |
| `diario` | 39 fechas de C1 (el lunes más 2 días por semana) | piloto de frecuencia |
| `entrenamiento` | 164 lunes | 13 más que antes, los que necesita C5 |

El corte C5 cae dentro del embargo del ADR-010, así que **sus etiquetas están incompletas**: el snapshot es del 2026-09-30 y lo convocado desde junio de 2026 todavía no terminaba. Sirve para comparar dos modelos sobre las mismas consultas, no para dar cifras absolutas. Por eso el corte se para el 2026-07-27: desde el 2026-08-03 ya casi no quedan ofertas registradas.

Las 6 500 consultas del piloto que caen en lunes son exactamente las 6 500 de C1, porque la muestra usa el mismo `md5(actor_id || '|' || fecha)`. Así la comparación entre lunes y otros días no mezcla proveedores distintos.

## 1. Prueba de permutación sobre M2

Las pruebas de `tests/temporal` revisan la capa oro y las features, pero ninguna revisaba el modelo ya entrenado. Con el 57 % de la ganancia de M2 en una sola feature, hacía falta.

### 1.1 Etiquetas barajadas

Se baraja qué candidato lleva el 1 dentro de cada consulta de entrenamiento y se reentrena M2 con los mismos hiperparámetros. También se baraja la parte de validación: si no, el early stopping miraría etiquetas de verdad.

| | NDCG@10 en C1–C4 |
|---|---|
| M2 de verdad | 0.4976 |
| M2 con etiquetas barajadas | 0.0040 |
| M0 (popularidad segmentada) | 0.0037 |
| aleatorio | 0.0030 |

- **M2 se cae al 0.8 % de su valor.** Los modelos barajados pararon entre 1 y 24 árboles: no encontraron nada que aprender. Si alguna feature trajera la etiqueta adentro, el modelo barajado seguiría cerca de 0.5.
- Contra M0 la diferencia es +0.0003 [−0.0006, +0.0012]: **son indistinguibles**. Sin etiquetas, M2 se reduce a ordenar por popularidad del ítem, que es lo único que queda cuando no hay nada personal que usar.
- **El criterio pre-registrado no se cumple al pie de la letra.** Pedía que el barajado quedara dentro del intervalo del aleatorio en los cuatro cortes, y en C3 (0.0062 contra [0.0024, 0.0045]) y C4 (0.0032 contra [0.0014, 0.0027]) queda fuera. El margen es de 0.001 a 0.003 de NDCG@10, medio punto porcentual del valor de M2.
- Lo revisé con las dos lecturas posibles de ese criterio (el nivel dentro del intervalo del azar, y la diferencia pareada con su propio intervalo) y las dos dan el mismo resultado, así que no hay dónde elegir. **Queda reportado como no cumple**, con el tamaño del efecto al lado.
- **Para el asesor:** lo que estaba mal especificado es el criterio, no el modelo. Comparar contra un orden puramente aleatorio es demasiado exigente, porque cualquier modelo que capte qué ítems reciben más ofertas en general le gana un poco. La comparación que sí dice algo es la de M0, y ahí no hay diferencia. La próxima vez el criterio debería escribirse contra la referencia de popularidad, no contra el azar.

### 1.2 Una feature sola

Se ordenan los candidatos con una sola feature, en la dirección que más le conviene, en el corte V.

| Feature | NDCG@10 en V |
|---|---|
| `x_texto_cos` | 0.3310 |
| `x_cubso_n` | 0.1890 |
| `x_entidad_n` | 0.1539 |
| `x_entidad_dias` (menor primero) | 0.1513 |
| `x_cubso_365` | 0.1451 |

- El umbral de revisión era 0.30 y **ninguna feature distinta de `x_texto_cos` se acerca**. La segunda saca 0.189, menos de la mitad de B.
- `x_texto_cos` sí lo pasa, pero eso ya se esperaba y se dijo en el ADR-011: es la señal principal y es legítima, porque el texto del ítem y el perfil de texto del proveedor se calculan as-of el lunes.
- Las que siguen son todas de coincidencia con el historial (rubro y entidad). Es lo que debería ser.

### 1.3 Permutar cada familia

Se baraja cada familia entre las filas del lunes y se vuelve a puntuar con el M2 ya entrenado, en 4 lunes de cada corte. No reentrena nada, así que mide algo distinto que la ablación: cuánto depende el modelo tal como está, sin dejar que se compense con otras features.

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

- **Correlación de orden (Spearman): 0.93.** Las dos formas de medir importancia dicen lo mismo, y el podio es el mismo: texto, geografía y entidad.
- Las pérdidas al permutar son siempre mayores que las de la ablación, que es lo esperado: al reentrenar sin una familia el modelo se apoya en las que quedan, y al permutar no puede.
- La única que se cruza es MYPE, última al permutar (+0.0004) y por encima de popularidad en la ablación (+0.0025 contra +0.0015). Las dos aportan casi nada, así que el orden entre ellas no dice mucho.

### Qué queda de este estudio

No se detecta fuga. La señal de M2 es la similitud de texto entre el ítem y lo que el proveedor ya ofertó, y las pruebas temporales de la Fase 2 ya garantizan que ese perfil se arma solo con ofertas conocidas al lunes. Lo que queda pendiente es dejar escrito que el criterio de la prueba de barajado estaba mal especificado.

## 2. Piloto de decisión diaria

El corte C1 con 39 fechas de decisión en vez de 13, y **los mismos M1 y M2 ya congelados**, sin reentrenar nada. La pregunta es qué cambia al mover la fecha de decisión, no si otro modelo sería mejor.

### 2.1 Cobertura de las ofertas

Sobre las 36 464 ofertas a ítems abiertos en la ventana del piloto:

| Frecuencia | Ofertas alcanzadas |
|---|---|
| Un lunes por semana | 67.2 % |
| Tres fechas por semana | 82.2 % |

Pasar de 1 a 3 fechas por semana recupera 15 puntos de cobertura. El 95.5 % que se midió en la Fase 2 sería con las 7.

### 2.2 El día de la decisión no cambia la calidad

| Modelo | Fechas lunes | Otras fechas |
|---|---|---|
| M1 | 0.3979 [0.3870, 0.4099] | 0.3986 [0.3895, 0.4085] |
| M2 | 0.4723 [0.4607, 0.4842] | 0.4774 [0.4674, 0.4877] |

Los intervalos se superponen por completo. Un modelo entrenado con lunes funciona igual cualquier otro día.

### 2.3 Los ítems de ventana corta no son más difíciles

Son 471 consultas en que el proveedor ofertó a un ítem que nunca está abierto un lunes, o sea uno que la frecuencia semanal no llega a mostrar nunca.

| Modelo | Con positivo de ventana corta | El resto |
|---|---|---|
| M1 | 0.4303 (n = 471) | 0.3976 |
| M2 | 0.5304 (n = 471) | 0.4744 |

Salen mejor que el resto, no peor.

### Qué queda de este estudio

Lo que se pierde con la decisión semanal es **cobertura, no precisión**. Los ítems que se pierden no son más difíciles de ordenar: simplemente no se muestran nunca. Eso convierte la frecuencia en una decisión de costo: con 3 fechas por semana el cómputo se triplica y la cobertura sube de 67 % a 82 %.

**Para el asesor:** con esto la propuesta de cambiar el ADR-004 a decisión diaria queda sostenida con números, y sin el riesgo de que las métricas se caigan. El piloto solo cubrió C1 y 3 fechas por semana; antes de cambiar el ADR convendría repetirlo con las 7 en un corte.


## 3. M4: arranque en frío

Un proveedor que nunca ofertó no tiene perfil ni historial: de sus 44 features quedan vivas las del ítem y las de MYPE, y M2 le saca 0.0122 de NDCG@10 en C1–C4, apenas por encima del azar. M4 entrena solo con lo que sí existe en ese caso (`ml/frio.py`), más dos columnas nuevas:

- `f_tipo_ruc`: si el RUC es de persona natural o jurídica.
- `f_depto_remype`: si el departamento del ítem es el de la acreditación REMYPE más reciente anterior al lunes.

Las dos se calculan al momento de entrenar y evaluar, así que las features de las Fases 2 y 3 no se tocaron. M4 no usa `m0_pop`, porque su segmento sale del historial y valdría una cosa al entrenar y otra al servir. El enrutador manda a M4 las consultas sin historial y deja el resto a M2.

### Por qué no se usa el registro del RNP

El onboarding que proponía la Fase 3 (pedirle al proveedor sus rubros y su región) tiene un sustituto aparente en `proveedores_registro`, que trae el capítulo del RNP y el domicilio. No sirve: de los 76 365 proveedores de esa tabla, 76 332 ganaron algún proceso. Los archivos anuales de CONOSCE solo listan a los que ganaron ese año, así que estar en la tabla ya es un resultado. Lo confirma la decisión de la Fase 1 y se mantiene.

Lo que sí se puede usar es REMYPE, que ya entraba as-of desde el ADR-002. Su problema es la cobertura: solo el 8 % de las consultas sin historial de evaluación tiene una acreditación anterior a su lunes.

### Grilla en V

Se midió solo en las consultas sin historial, que son las únicas que M4 va a ordenar.

| Entrena con | Parámetros | NDCG@10 en V sin historial |
|---|---|---|
| todas | 15 / 50 | 0.0211 |
| todas | 15 / 200 | 0.0178 |
| todas | 31 / 50 | 0.0200 |
| todas | 31 / 200 | 0.0167 |
| solo_frio | 15 / 50 | 0.0199 |
| solo_frio | 15 / 200 | 0.0172 |
| solo_frio | 31 / 50 | 0.0229 |
| **solo_frio** | **31 / 200** | **0.0244** |

Ganó entrenar solo con las consultas sin historial, aunque son 1 676 contra 18 565. Las ocho quedaron entre 0.017 y 0.024, así que la elección no es muy firme.

### El criterio no se cumple

| Corte | Consultas | M4 | M2 | Diferencia [IC 95 %] | Relativa |
|---|---|---|---|---|---|
| C5 (confirmación) | 311 | 0.0192 | 0.0123 | +0.0069 [−0.0045, +0.0187] | +56.0 % |
| C1–C4 (exploratorio) | 1 851 | 0.0188 | 0.0122 | +0.0066 [+0.0020, +0.0118] | +54.2 % |

- El efecto es casi el mismo en los dos lados, un 55 % relativo, pero **en C5 el intervalo incluye 0**. Con 311 consultas sin historial en nueve lunes no alcanza para distinguirlo de cero.
- El enrutador no rompe nada: sobre las 4 500 consultas de C5 la diferencia global es +0.0005 [−0.0003, +0.0014].
- **Decisión: no se adopta M4. Se queda M2 solo**, como dice el ADR-011. El resultado positivo de C1–C4 no cuenta, porque `f_depto_remype` se diseñó mirando una estadística de esos mismos cortes.

### Por qué falla: la mitad del problema sí se resuelve

Al ver que el criterio no se cumplía partí las consultas sin historial según tengan o no acreditación REMYPE anterior a su lunes. **Esta partición no estaba pre-registrada**, así que explica el resultado pero no lo reemplaza.

| Corte | Con REMYPE | Consultas | M4 | M2 | Diferencia [IC 95 %] |
|---|---|---|---|---|---|
| C5 | sí | 22 | 0.1170 | 0.0084 | +0.1086 [+0.0291, +0.2176] |
| C5 | no | 289 | 0.0118 | 0.0126 | −0.0008 [−0.0107, +0.0098] |
| C1–C4 | sí | 150 | 0.0759 | 0.0068 | +0.0691 [+0.0365, +0.1024] |
| C1–C4 | no | 1 701 | 0.0138 | 0.0127 | +0.0011 [−0.0032, +0.0056] |

- Cuando se sabe el departamento declarado del proveedor, el NDCG@10 pasa de 0.008 a 0.117 en C5: **catorce veces**, y el intervalo no toca 0 ni con 22 consultas. En C1–C4 es once veces, con 150.
- Cuando no se sabe, **no cambia nada**. Entrenar con consultas frías, por sí solo, no aportó.
- Todo el efecto está en una sola columna, y por eso el agregado se diluye: solo el 7 % de las consultas frías de C5 tiene esa columna llena.
- La importancia del modelo lo dice igual: `f_depto_remype` es el 5.3 % de la ganancia en C5 y las features del ítem el 89.6 %, pero son esas features del ítem las que no mueven la aguja.

### Qué queda de este estudio

El arranque en frío **no se resuelve con los datos que hay**, pero ahora se sabe exactamente qué falta: la región del proveedor. Con ella el modelo llega a 0.117, que es un nivel utilizable; sin ella se queda en 0.012, que es el azar.

**Para el asesor:** esto convierte el onboarding que proponía la Fase 3 de una corazonada en una medida. Pedirle al proveedor nuevo su región al registrarse es la intervención que más rinde, y el número de arriba es una cota de lo que daría. Dos cosas para decidir:

1. Si vale la pena pre-registrar un corte de confirmación más largo (C5 tiene 9 lunes y 311 consultas frías; harían falta unas cuatro veces más para que el criterio pueda cumplirse).
2. Si se acepta REMYPE como sustituto del dato declarado mientras no haya onboarding, sabiendo que cubre el 8 %.

## Qué cambió en el proyecto

- `pipelines/protocolo.py`: corte C5, fechas del piloto y `fechas_de(corte, rol)`.
- `pipelines/oro.py`: candidatos en las fechas del piloto y consultas de los roles `confirmacion` y `diario`.
- `ml/frio.py` y `ml/permutacion.py`: nuevos.
- `ml/experimento.py`: pasos `permutacion`, `diario` y `frio`; `evaluar` acepta el rol.
- `ml/modelos.py`: `datos_entrenamiento` usa `protocolo.inicio_de(corte)`, para que sirva también en C5.
- `ml/reporte.py`: tablas de esta fase en `docs/fase3b/resultados.md`.
- Pruebas: `tests/unit/test_permutacion.py` (5) y tres más en `tests/temporal/test_oro.py`, que revisan los roles nuevos, que M4 no use nada de historial y que sus columnas no miren el futuro.

## Gate de salida

| Pedía | Resultado |
|---|---|
| Revisar si M2 tiene fuga | Hecho. Con las etiquetas barajadas se cae al 0.8 % y empata con M0. El criterio literal no se cumple en C3 y C4, por 0.001 a 0.003 de NDCG@10 |
| Medir qué cuesta decidir solo los lunes | Hecho. Se pierde cobertura (67 % contra 82 % con tres fechas), no precisión |
| Probar si se puede hacer algo con el arranque en frío | Hecho. No se adopta M4, pero queda medido que con la región declarada el NDCG@10 sube catorce veces |
| No tocar las Fases 2 y 3 | `baselines` y `m2` volvieron a dar los mismos 2 357 valores, sin una diferencia |

## Lo que queda como limitación

- C5 tiene etiquetas incompletas y solo 9 lunes. Ningún número absoluto suyo sirve como resultado del sistema.
- El piloto diario cubrió C1 y 3 fechas por semana, no las 7, y no reentrenó los modelos con fechas diarias.
- `f_depto_remype` cubre el 8 % de las consultas sin historial. Para el otro 92 % no hay nada personal del proveedor.
- La partición por REMYPE de la sección 3 es posterior a ver el resultado. Hay que pre-registrarla si se quiere usar como criterio.
- El criterio de la prueba de barajado quedó mal escrito (contra el azar en vez de contra la popularidad). Se corrige en el próximo ADR, no en este.

## Nota posterior (2026-11-12): el estudio 3 quedó superado

Lo que esta fase dejó escrito sobre el arranque en frío sigue siendo correcto como diagnóstico, pero **su conclusión ya no es la última**. La fase identificó que lo que faltaba era la región del proveedor y que el problema era de cobertura (8 %), no de efecto. El padrón reducido del RUC de SUNAT sube esa cobertura al 70.2 % y con eso **M4 pasa el criterio del ADR-011 sin cambiarle una palabra**: en C5 sube de 0.0123 a 0.0889 de NDCG@10, con el intervalo lejos de 0.

El detalle está en el ADR-014 y en `docs/fase6/resultados.md`. Esta sección se deja como estaba, porque es el registro de lo que se sabía el 2026-10-28.
