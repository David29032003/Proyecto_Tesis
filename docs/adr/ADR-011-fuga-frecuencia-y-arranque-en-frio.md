# ADR-011: Prueba de fuga, frecuencia de decisión y arranque en frío

Estado: propuesto (2026-10-28), pendiente de confirmar con el asesor. Se escribió y se guardó en git antes de correr nada, igual que el ADR-010.

## Contexto

Las Fases 2 y 3 dejaron tres preguntas abiertas que no se pueden responder con lo que ya está corrido:

1. **¿El NDCG@10 de 0.498 de M2 es real?** Una sola feature (`x_texto_cos`) explica el 57 % de la ganancia. Las pruebas temporales de la Fase 2 revisan la capa oro y las features, pero ninguna revisa el modelo ya entrenado. Si alguna feature encapsulara la etiqueta, las pruebas actuales no lo verían.
2. **¿Cuánto distorsiona decidir solo los lunes?** El 22.9 % de los ítems nunca está abierto un lunes y ahí cae el 29.5 % de las ofertas (ADR-010, Consecuencias). Está declarado como limitación, pero no se midió si los modelos funcionan igual en los ítems de ventana corta.
3. **¿Se puede hacer algo con los proveedores sin historial?** Son el 7 % de las consultas y M2 les da 0.012 de NDCG@10, casi el azar. La Fase 3 lo dejó como pendiente para un onboarding en la Fase 4, sin medir nada offline.

Nada de esto cambia M2 ni los resultados ya reportados. M2 sigue siendo el modelo adoptado con el criterio del ADR-010.

### Contaminación que se declara de entrada

Para decidir si valía la pena construir el estudio 3 se miró una estadística descriptiva sobre las consultas de evaluación de C1–C4: de los proveedores sin historial que sí tienen una acreditación REMYPE anterior al lunes, el 65.7 % de sus ofertas va a ítems de su mismo departamento, contra el 13.3 % de los candidatos de ese lunes. Esa mirada usó cortes de prueba, así que **el resultado de M4 en C1–C4 queda como exploratorio** y la decisión se toma en un corte nuevo (C5), que nunca se ha mirado.

## Decisión

### Corte C5 de confirmación

- Lunes del 2026-06-01 al 2026-07-27 (9 lunes), dentro del periodo que el ADR-010 dejó en embargo.
- Se usa con `rol = 'confirmacion'`, una tabla aparte de `rol = 'evaluacion'`. Los cortes V y C1–C4 no cambian ni una fila.
- **Sus etiquetas están incompletas**: el snapshot es del 2026-09-30 y los procesos convocados desde junio de 2026 todavía no terminaban. Los candidatos por lunes bajan de 2 457 a 1 056 y los proveedores activos de 2 700 a 1 077. Desde el 2026-08-03 ya casi no quedan ofertas registradas, por eso el corte termina el 2026-07-27.
- Por eso C5 **solo sirve para comparar modelos entre sí** sobre las mismas consultas, no para dar cifras absolutas. Los niveles de NDCG@10 de C5 no se comparan con los de C1–C4 ni se reportan como resultado del sistema.

### Estudio 1: prueba de permutación sobre M2

Tres pruebas sobre el modelo ya entrenado, con los mismos hiperparámetros del ADR-010 y sin tocar features:

| Prueba | Qué se hace | Qué se espera |
|---|---|---|
| Etiquetas barajadas | Se baraja `y` dentro de cada consulta de entrenamiento, se reentrena M2 y se evalúa normal | NDCG@10 dentro del intervalo del modelo aleatorio |
| Una feature sola | Se ordenan los candidatos con una sola feature (y con su negativo), en V | Ninguna feature distinta de `x_texto_cos` llega a 0.30 |
| Permutar familias en prueba | Se baraja cada familia entre consultas del mismo lunes y se vuelve a puntuar con M2 | El orden de las familias se parece al de la ablación |

- La primera prueba es la que decide: si el modelo con etiquetas barajadas saca un NDCG@10 por encima del intervalo del aleatorio, hay fuga y hay que revisar las features antes de seguir.
- El umbral de 0.30 de la segunda es dos tercios de B (M1 = 0.4147 en C1–C4). Se espera que `x_texto_cos` lo supere: es la señal principal y conocida, no un hallazgo.
- La tercera es descriptiva. Se reporta la correlación de Spearman entre el orden de las familias por pérdida permutada y el orden de la ablación de la Fase 3.
- Las tres se corren sobre V y C1–C4. No eligen nada ni cambian ningún modelo: son un diagnóstico.

### Estudio 2: piloto de decisión diaria

- Se toma el corte C1 y, por cada una de sus 13 semanas, se agregan **2 fechas de decisión** además del lunes, elegidas por el menor `md5(fecha || '|diario')` entre los seis días que no son lunes. Quedan 39 fechas de decisión en vez de 13.
- Se usa `rol = 'diario'`. En esas filas la columna `lunes` es la fecha de decisión y puede no ser lunes.
- Se evalúan **los mismos modelos ya congelados** (M1 con sus pesos de V y el M2 del corte C1), sin reentrenar nada. La pregunta es qué cambia al mover la fecha de decisión, no si otro modelo sería mejor.
- Se reporta:
  - NDCG@10 en las fechas lunes y en las fechas no lunes, con su intervalo.
  - La misma comparación restringida a las consultas cuyos positivos incluyen al menos un ítem que nunca está abierto un lunes.
  - Qué parte de las ofertas de las 13 semanas queda cubierta con 1 y con 3 fechas por semana.
- No hay criterio de adopción. Es insumo para que el asesor decida si cambia el ADR-004.

### Estudio 3: M4, arranque en frío

- **M4 solo ve lo que existe de un proveedor que nunca ofertó**: features del ítem (`i_*`), popularidad global, MYPE as-of (`p_mype_*`) y dos features nuevas:
  - `f_tipo_ruc`: si el RUC es de persona natural o jurídica.
  - `f_depto_remype`: si el departamento del ítem es el de la acreditación REMYPE más reciente anterior a `t`, nulo si no hay acreditación.
- No usa `m0_pop` (su segmento depende del historial, así que valdría distinto al entrenar y al servir) ni ninguna feature `x_*` o `p_*` de actividad.
- Las dos features nuevas **no se agregan a M2**: se calculan aparte, al momento de entrenar y evaluar M4, para que las features de las Fases 2 y 3 queden como están.
- Se entrena con LightGBM LambdaRank, con los mismos datos de entrenamiento del ADR-010. En el corte V se eligen, y después no se tocan:
  - si entrena con todas las consultas o solo con las de proveedores sin historial;
  - `num_leaves` en {15, 31} y `min_data_in_leaf` en {50, 200}.
- **Enrutador:** una consulta de proveedor sin historial as-of `t` la ordena M4; las demás las ordena M2. El enrutador no mira nada más.
- **Criterio de adopción (se decide en C5):**
  - En C5, el NDCG@10 de M4 en las consultas sin historial es mayor que el de M2 y el intervalo de confianza del 95 % de la diferencia no incluye 0.
  - En C5, el enrutador no baja el NDCG@10 global frente a M2 solo: el intervalo de la diferencia no puede quedar entero por debajo de 0.
  - Si no se cumple, se reporta como resultado negativo y se queda M2 solo.
- C1–C4 se reportan igual, marcados como exploratorios por la contaminación declarada arriba.

## Consecuencias

- `make oro` pasa a escribir también las consultas de C5 y las del piloto diario. Las filas de V y C1–C4 no cambian, así que M2 y todo lo de las Fases 2 y 3 se reproduce igual.
- Se agregan tres experimentos nuevos (`permutacion`, `diario`, `frio`), cada uno con su registro en `data/experimentos/`, como pide H-07.
- Límites que se declaran:
  - C5 tiene etiquetas incompletas, así que ningún número absoluto suyo sirve como resultado del sistema.
  - El piloto diario solo cubre C1 y 3 fechas por semana, no las 7.
  - `f_depto_remype` solo existe para los proveedores con acreditación REMYPE anterior al lunes: el 8 % de las consultas sin historial de evaluación y el 12 % de las de entrenamiento. Para el otro 90 % M4 no tiene nada personal del proveedor y solo puede ordenar por el ítem.
  - La fuente REMYPE ya se usaba as-of desde el ADR-002; esto no agrega una fuente nueva, solo una columna de la misma tabla.
