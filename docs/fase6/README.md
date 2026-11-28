# Fase 6: la región declarada y los embeddings densos

Fecha: 2026-11-12. No está en la hoja de ruta del informe: son dos pendientes que quedaron abiertos y que se cierran antes del segundo entregable. El pre-registro está en el ADR-014 y el ADR-015, los dos escritos y guardados en git antes de correr los experimentos.

Nada de esto cambia M2 ni los resultados de las Fases 2 y 3.

## De dónde salen los dos estudios

**1. El arranque en frío quedó medido y sin resolver.** La Fase 3b mostró que a las consultas sin historial les falta una sola cosa: la región del proveedor. Con ella M4 llega a 0.117 de NDCG@10 y sin ella se queda en 0.012. El criterio del ADR-011 no se cumplió porque el REMYPE cubre el 7.7 % de esas consultas: el problema era de **cobertura, no de efecto**. La propia fase lo dejó escrito: «ahora se sabe exactamente qué falta».

**2. El ADR-007 pre-registró los embeddings y nunca se probaron.** Dice «M3: LightFM, two-tower o embeddings». Se probó two-towers, perdió por 43 % y se reportó como resultado negativo. La casilla de los embeddings siguió vacía, y mientras tanto `x_texto_cos` —similitud TF-IDF— acumula el 57 % de la ganancia de M2.

## Cómo correrlo

```
make padron        procesa el padron de SUNAT y valida el supuesto temporal (~1 min)
make frio          M4 con la region declarada, mas la ablacion de sus columnas (~15 min)
make embeddings    embebe los 517 559 textos distintos con el modelo congelado (~2 h en CPU)
make features      regenera los 277 archivos con la columna x_emb_cos (~15 min)
make m5            M5a y M5b con los hiperparametros de M2 (~30 min)
make reporte       docs/fase6/resultados.md
```

El ZIP del padrón se descarga a mano a `data/bronze/sunat/snapshot=<fecha>/` y se registra con `make verificar`. El modelo de embeddings tiene que estar en la caché local de Hugging Face; después corre sin red.

## 1. La región declarada (ADR-014)

El **padrón reducido del RUC de SUNAT** es público, gratuito y no necesita API key. Sube la cobertura de la región del 7.7 % al **70.2 %** de los proveedores sin historial, y con eso M4 pasa el criterio del ADR-011 **sin cambiarle una palabra**.

| | NDCG@10 en C5 frío |
|---|---|
| M2 | 0.0123 |
| M4 con la región declarada | **0.0889** |
| Diferencia | +0.0766 [+0.0541, +0.1023], **+621.5 %** |

El enrutador no rompe nada: la diferencia global en C5 es +0.0053 [+0.0037, +0.0070].

Tres cosas que esta fase declara de entrada, porque son las que se pueden objetar:

- **El padrón es un snapshot sin vigencias** y se usa as-of. El supuesto está medido contra el REMYPE, que sí trae fecha: coinciden en el 90.5 % de 28 555 actores y la coincidencia no cae con la antigüedad de la acreditación. Un departamento desactualizado solo puede apagar la columna, así que el sesgo va **contra** M4.
- **C5 se mira por segunda vez.** Se reporta el intervalo corregido por multiplicidad: excluye 0 incluso al 99 %.
- **`f_pop_depto_item` no estaba pre-registrada.** Se midió su ablación (−0.0039 [−0.0196, +0.0132]) y **se sacó**: no aportaba nada. Con eso M4 queda exactamente con las dos columnas del ADR-011, así que lo único que cambió en todo el estudio es la fuente de la región.

La columna pasó a llamarse `f_depto_declarado`: ya no sale solo del REMYPE, sino de tres fuentes (REMYPE as-of, onboarding del servicio y padrón).

### El servicio también enruta

Con M4 adoptado, `servicio/recomendador.py` dejó de servir M2 a todos: ahora usa el mismo enrutador que se evaluó. Hay dos pruebas que lo fijan, una que comprueba que las consultas frías van a M4 y otra que el puntaje de servir es idéntico al de la evaluación.

La región del onboarding entra por parámetro desde la API y no se lee de `servicio.duckdb`, porque la API ya tiene esa base abierta para escritura y el lock de DuckDB es por proceso.

## 2. M5: embeddings densos (ADR-015)

El criterio es **el mismo del ADR-007 que se le aplicó a M3**, porque M5 ocupa esa casilla: 5 % relativo en 3 de 4 cortes, intervalo que no incluya 0, y nada peor que −5 % en los proveedores sin historial. Dos variantes: M5a suma `x_emb_cos` a las 44 features de M2, y M5b reemplaza `x_texto_cos` por `x_emb_cos`.

### Resultado: **no se adopta ninguna de las dos**

| Variante | NDCG@10 en C1–C4 | Diferencia contra M2 [IC 95 %] | Relativa |
|---|---|---|---|
| M5a (TF-IDF + embedding) | 0.5033 | **+0.0057 [+0.0037, +0.0077]** | +1.1 % |
| M5b (solo embedding) | 0.4865 | **−0.0111 [−0.0138, −0.0083]** | −2.2 % |
| M2 (adoptado) | 0.4976 | — | — |

Las tres cosas que dice esta tabla, y que son el resultado de la fase:

**1. El embedding sí aporta señal, pero poca.** M5a le gana a M2 en los cinco cortes, con el intervalo por encima de 0 en C1–C4 y en cuatro de los cinco cortes por separado. Es un efecto real y reproducible, no ruido. Pero es de **1.1 %**, y el criterio pedía 5 %: **no alcanza**. La ganancia se reparte así dentro de M5a:

| | Parte de la ganancia |
|---|---|
| `x_texto_cos` (TF-IDF) | ~52 % |
| `x_emb_cos` (embedding) | ~16 % |

El embedding se lleva una sexta parte de la ganancia del modelo **sin desplazar al TF-IDF**, que sigue siendo la primera. Las dos columnas correlacionan 0.47, o sea que miden cosas parecidas pero no la misma. Son complementarias.

**2. El TF-IDF es la mejor representación para esta tarea, y eso es un hallazgo.** M5b, que cambia una por otra, pierde 2.2 % con el intervalo entero por debajo de 0. Dicho de otro modo: el modelo de embeddings multilingüe, con 12 capas y 250 mil piezas de vocabulario, **ordena peor** que una bolsa de palabras ajustada al corpus. Tiene sentido: las descripciones de los ítems son nomenclatura administrativa, no prosa, y ahí la coincidencia léxica exacta de un código o un término técnico vale más que la similitud semántica.

**3. Falla la condición del segmento frío, por 0.0013 de NDCG@10.** M5a baja de 0.0122 a 0.0109 en las consultas sin historial: **−10.5 % relativo pero −0.00128 absoluto**, sobre una base que es casi el azar. Es la misma situación que la prueba de barajado del ADR-011, que tampoco cumplió el criterio literal y por un margen parecido. Queda reportado como **no cumple**, con el tamaño del efecto al lado.

La causa es mecánica y estaba anticipada en el ADR-015: un proveedor sin historial no tiene perfil de texto, así que `x_emb_cos` vale 0 en todas sus filas. Agregar una columna constante no le da información al modelo en ese segmento, pero sí le cambia los cortes de los árboles. Lo que no se anticipó es que el cambio fuera para abajo en vez de quedar igual.

### Nota sobre el criterio, para el asesor

El umbral de 5 % se escribió en el ADR-007 para **M3, un modelo entero** (LightFM o dos torres) que podía reemplazar a M2. Aplicado a **una feature agregada** es un umbral que casi ningún resultado honesto iba a cruzar: una sola columna que mueva el NDCG@10 un 5 % sería extraordinaria. El criterio se aplicó como estaba escrito y la decisión es la que sale de ahí, pero para una próxima feature conviene pre-registrar un umbral acorde al tamaño del cambio.

La condición del segmento frío también envejeció: se escribió cuando M2 ordenaba todas las consultas. **Desde el ADR-014 las consultas frías las ordena M4**, así que ese segmento ya no lo sirve este modelo. No se cambió el criterio por eso —sería reescribirlo después de ver el resultado—, pero vale decirlo.

### Lo que se decidió antes de ver resultados, y se respetó

- Hiperparámetros **los de M2**, sin grilla nueva: ajustarla para M5 y no para M2 sesgaría la comparación.
- El modelo de embeddings está **congelado** y nunca ve etiquetas. Lo único que se ajusta con datos del proyecto es la media del centrado, con la misma restricción que el TF-IDF (solo ítems anteriores al primer corte).
- **No se espera mejora en frío**: un proveedor sin historial no tiene perfil de texto, así que ahí `x_emb_cos` es nula igual que `x_texto_cos`.

### La invariante que había que probar

`x_emb_cos` se escribe en los 277 archivos de features pero **no entra en `FEATURES`**, así que M2 tiene que entrenar con las mismas 44 columnas y dar exactamente lo mismo. Se comprobó volviendo a correr `make m2` y comparando valor por valor con el resumen previo: **los 713 valores salieron idénticos** (`make m2-igual`). Las Fases 2 y 3 se reproducen sin una diferencia.

## Qué cambió en el proyecto

- `pipelines/padron_sunat.py` y `ml/embeddings.py`: nuevos, con sus targets `make padron` y `make embeddings`.
- `pipelines/bronze_manifest.py` sube a v2: distingue un zip de un xlsx y describe el txt de adentro.
- `ml/frio.py`: el padrón como tercera fuente de región, `f_depto_remype` → `f_depto_declarado`, `region_declarada()` para el servicio y columnas opcionales para la ablación.
- `ml/features.py`: `x_emb_cos` se escribe en los parquet pero **no entra en `FEATURES`**, así M2 se entrena con las mismas 44 columnas.
- `ml/evaluacion.py`: `bootstrap_niveles()` para el intervalo corregido por multiplicidad.
- `ml/experimento.py`: paso `m5`, ablación de las columnas de M4 e intervalo corregido en `criterio_m4`.
- `servicio/recomendador.py` y `servicio/api.py`: el enrutador de M4 y la región declarada.
- `ml/reporte.py`: `fase6()`.
- Pruebas nuevas: 5 en `tests/unit/test_padron.py` y 3 en `tests/unit/test_servicio.py`.

## Lo que queda como limitación

- El padrón cubre el 68.9 %, y con el REMYPE se llega al 70.2 %, no al 100 %: el resto son RUCs sin ubigeo publicado. Para ellos M4 sigue sin nada personal del proveedor.
- SUNAT actualiza el padrón periódicamente. Un snapshot nuevo cambia el sha-256 y, en principio, los resultados. El usado queda fijado en el manifest.
- C5 sigue teniendo etiquetas incompletas y solo 9 lunes: ningún número absoluto suyo sirve como resultado del sistema.
- **El onboarding no mueve nada en la demo.** El filtro `valid_from < t` es correcto, pero una región declarada hoy (2026-11-12) no puede entrar en la recomendación de un lunes de 2025. El onboarding sirve para lunes posteriores a la declaración, y el corte más reciente de los datos es anterior. Hay una prueba que fija esa frontera.
- El embebido tarda 133 minutos en CPU y ocupa 1 GB. Vuelve a pagarse si cambia el texto de los ítems.
- No se probó un cross-encoder de reordenamiento: exigiría una pasada del modelo por cada par proveedor × ítem.
- El modelo de embeddings es de dominio general y está congelado. Uno ajustado a texto de contrataciones peruanas probablemente rendiría más, pero ajustarlo con datos del proyecto abre la puerta a la fuga y quedó fuera de alcance. Es la vía más prometedora si alguien quiere retomar M5.
- El umbral de 5 % del ADR-007 estaba calibrado para un modelo entero, no para una feature. Se aplicó como estaba escrito.

## Gate de salida

| Pedía | Resultado |
|---|---|
| Subir la cobertura de la región del arranque en frío | Hecho. Del 7.7 % al 70.2 % con el padrón de SUNAT, que es público y gratuito |
| Decidir M4 con el criterio del ADR-011 | Hecho. **Se adopta**: C5 frío 0.0889 contra 0.0123, IC excluye 0 incluso al 99 % |
| Medir el supuesto temporal del padrón | Hecho. 90.5 % de coincidencia con el REMYPE, sin degradarse por antigüedad |
| Cerrar la casilla de embeddings del ADR-007 | Hecho. **No se adopta**: M5a suma 1.1 % y el criterio pedía 5 %; M5b pierde 2.2 % |
| No tocar M2 ni las Fases 2 y 3 | Los 713 valores de `m2/resumen.json` salieron idénticos |
