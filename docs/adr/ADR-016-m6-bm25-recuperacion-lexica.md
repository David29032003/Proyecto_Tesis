# ADR-016: M6, BM25 como representación léxica del texto

Estado: propuesto (2026-11-27). **Escrito y guardado en git antes de correr el experimento**, igual que el ADR-010, el ADR-011 y el ADR-015.

## Contexto

La Fase 6 dejó una conclusión a medias. El ADR-015 enfrentó el TF-IDF contra los embeddings densos y encontró que, a solas, el TF-IDF ordena mejor (M5b pierde 2.2 %): la coincidencia léxica exacta vale más que la similitud semántica en la nomenclatura administrativa de las compras del Estado. El informe cerró con esa frase.

El problema es que la comparación usó **el TF-IDF más simple**: coseno entre vectores con peso `tf-idf` y `sublinear_tf`. Esa es la línea léxica débil. La línea léxica fuerte, el estándar de recuperación de información desde hace veinte años, es **BM25** (Robertson y Zaragoza, *The Probabilistic Relevance Framework*, 2009). Cualquiera que lea el informe va a preguntar lo mismo: «si la conclusión es que lo léxico gana, ¿probaron el método léxico que de verdad se usa?». Mientras esa casilla esté vacía, la afirmación «el TF-IDF es la mejor representación para esta tarea» no está demostrada: solo se mostró que le gana a los embeddings, no que sea lo mejor que lo léxico puede dar.

BM25 se diferencia del coseno TF-IDF en tres cosas que importan justo en este dominio:

- **Saturación de la frecuencia** (parámetro `k1`): que un término aparezca cinco veces en una descripción no vale cinco veces más que una. En descripciones cortas y repetitivas de bienes, esto evita que un término repetido domine el puntaje.
- **Normalización por longitud** (parámetro `b`): un ítem con una descripción larga no gana solo por tener más palabras. El coseno normaliza por norma L2, que no es lo mismo que por longitud del documento.
- **IDF probabilístico**: BM25 usa `ln((N − df + 0.5)/(df + 0.5) + 1)`, que castiga los términos muy comunes más agresivamente que el IDF del TF-IDF.

Ninguna de las tres es obviamente mejor para ordenar candidatos a un proveedor. Por eso se mide, no se supone.

## Decisión

Se agrega **M6**: M2 con una feature de texto léxica calculada con BM25 en lugar de (o además de) el coseno TF-IDF.

### La feature

`x_bm25`: puntaje BM25 del ítem candidato visto como documento, frente al perfil de texto del proveedor visto como consulta. Se construye **en paralelo exacto a `x_texto_cos`**, cambiando solo la función de ponderación:

1. El «documento» de cada ítem es el mismo texto que ya usa el TF-IDF (`descripcion_item` + `cubso_descripcion`), con sus frecuencias de término crudas.
2. El peso BM25 del término `t` en el documento `d` es
   `w(t,d) = IDF(t) · f(t,d)·(k1+1) / (f(t,d) + k1·(1 − b + b·|d|/avgdl))`,
   con `k1 = 1.5`, `b = 0.75` (los valores por defecto del método, fijados de antemano y no ajustados, para no darle a BM25 una ventaja de ajuste que el TF-IDF no tiene).
3. La «consulta» del proveedor es la suma de las frecuencias de término de los ítems a los que ofertó, con el peso de la regla de atribución, sobre `interacciones_conocidas(t, regla)`. El vector se normaliza en L2, igual que se normaliza el perfil TF-IDF, para que la feature sea comparable entre consultas.
4. `x_bm25` es el producto punto entre el vector de consulta normalizado y el vector de pesos BM25 del ítem.

El paso 3 reusa la misma tabla `h` que `ml/features.py` arma as-of `t` para `x_texto_cos` y `x_emb_cos`, así que la disciplina temporal es idéntica a la que ya está probada.

### De dónde salen el IDF, el df y el avgdl

- El vocabulario es el mismo del TF-IDF (`ml/texto.py`), ya ajustado solo con ítems visibles antes del inicio del primer corte (ADR-010).
- `df` (en cuántos documentos aparece el término), `N` (total de documentos) y `avgdl` (longitud media del documento) se calculan **solo con los ítems visibles antes del primer corte**, con la misma restricción que el TF-IDF, para no filtrar nada del futuro.
- Con eso la matriz de pesos BM25 del lado documento es independiente del corte, igual que el vocabulario TF-IDF, y se calcula una sola vez para los 706 214 ítems.

### Por qué esto no es fuga

BM25 no se entrena ni ve etiquetas: es una fórmula cerrada con dos constantes fijas. Lo único que se ajusta con datos es el IDF y el avgdl, y se calculan con la misma restricción temporal que el TF-IDF. Es, por construcción, tan limpio como `x_texto_cos`.

### Las dos variantes que se prueban

| Modelo | Features | Qué pregunta responde |
|---|---|---|
| **M6a** | las 44 de M2 **+** `x_bm25` | ¿BM25 aporta algo que el coseno TF-IDF no tiene? |
| **M6b** | las 44 de M2 con `x_texto_cos` **reemplazada** por `x_bm25` | de los dos métodos léxicos, ¿cuál ordena mejor a solas? |

M6b es la comparación que enfrenta los dos métodos léxicos. M6a dice si son complementarios o si BM25 solo repite lo que el coseno ya captura.

Los hiperparámetros son **los mismos de M2**, igual que en M5: no se corre grilla nueva, porque ajustarla para M6 y no para M2 sesgaría la comparación.

### Criterio de adopción

Es **el mismo del ADR-007**, palabra por palabra, porque M6 compite por la misma casilla de «mejor representación del texto» que M5:

- Mejora el NDCG@10 de M2 en al menos **5 % relativo**, en al menos **3 de 4** cortes rodantes (C1–C4).
- El intervalo de confianza del 95 % (bootstrap por proveedor) de la diferencia **no incluye 0**.
- **No empeora más de 5 %** en el segmento de proveedores sin historial.

Se aplica por separado a M6a y a M6b. Si ninguna pasa, se reporta como resultado negativo y se queda M2.

### Lo que se reporta aunque no se adopte

- La tabla de tres vías que cierra el estudio de representación: **coseno TF-IDF (M2), BM25 (M6b) y embedding denso (M5b)**, cada uno como representación única de texto, frente a M2. Es el verdadero aporte de esta fase: no «lo léxico gana», sino qué método léxico y por cuánto.
- La correlación entre `x_bm25` y `x_texto_cos`, y entre `x_bm25` y `x_emb_cos`, para ver si los tres miden lo mismo o cosas distintas.
- El reparto de la ganancia por importancia dentro de M6a, igual que se hizo con M5a.
- El resultado en el segmento sin historial. Un proveedor sin historial no tiene consulta de texto, así que `x_bm25` es nula ahí igual que `x_texto_cos`: **no se espera mejora en frío** y se declara de entrada.

## Consecuencias

- `ml/texto.py` gana un paso que escribe `data/gold/texto/items_bm25.npz` (706 214 × vocabulario, sparse, los pesos BM25 del lado documento) y su sha-256 en `meta.json`. El resto de las salidas de `texto.py` no cambia: se verifica que el sha-256 del `items_tfidf.npz` sigue igual, así que M1 y M2 no se tocan.
- `x_bm25` se escribe en los parquet de features **pero no entra en `FEATURES`**, igual que `x_emb_cos`. M2 y todo lo de las Fases 2 y 3 se entrena con las mismas 44 columnas y se reproduce igual. Se verifica volviendo a correr `m2` y comparando su `resumen.json` valor por valor.
- Regenerar las features con la columna nueva reescribe los 277 archivos; el contenido de las 44 columnas viejas no cambia.
- BM25 **no agrega ninguna dependencia nueva**: es aritmética sobre las matrices dispersas que ya produce `scikit-learn`. Esta es su ventaja práctica frente a M5, que arrastra `sentence-transformers` y dos horas de cómputo. BM25 se calcula en segundos y no necesita red ni GPU (ADR-001).
- Límite que se declara: BM25 sigue siendo bolsa de palabras. No resuelve el caso de sinónimos que motivó M5 («LAPTOP» ≠ «COMPUTADORA PORTATIL»); lo que mejora es cómo pondera las coincidencias que sí hay. Si M6 le gana a M5b, el mensaje es que en este dominio la ponderación léxica fina importa más que la semántica; si pierde, que ni el mejor método léxico alcanza.
