# ADR-015: M5, embeddings densos de texto

Estado: propuesto (2026-11-12). **Escrito y guardado en git antes de correr el experimento**, igual que el ADR-010 y el ADR-011. Los números de la sección «Lo que ya se midió» son de un sondeo descriptivo sobre una muestra de ítems, sin etiquetas y sin tocar ningún corte.

## Contexto

Dos cosas quedaron abiertas y se cruzan en el mismo punto.

**1. El ADR-007 pre-registró los embeddings y nunca se probaron.** Dice textualmente: «**M3:** LightFM, two-tower o embeddings». De las tres se probó una, two-towers, que perdió por 43 % (`docs/fase3/resultados.md`) y se reportó como resultado negativo. La casilla de los embeddings sigue vacía.

**2. Una sola feature explica el 57 % de M2.** `x_texto_cos` es la similitud coseno entre el ítem y el perfil de texto del proveedor, construida con TF-IDF. La prueba de permutación de la Fase 3b confirmó que la señal es legítima y no una fuga, y que ninguna otra feature se le acerca (0.331 contra 0.189 de la segunda). Pero TF-IDF es bolsa de palabras: dos ítems que dicen lo mismo con palabras distintas no se parecen para él.

Las compras del Estado peruano están llenas de ese caso: «COMPUTADORA PORTATIL», «LAPTOP» y «EQUIPO DE COMPUTO PORTATIL» son el mismo bien y no comparten tokens. Si el 57 % de la ganancia pasa por ahí, vale medir qué se gana con una representación que sí capture sinónimos.

### Lo que ya se midió (descriptivo, sin etiquetas)

Sondeo sobre 2 408 ítems al azar con rubro CUBSO conocido (1 286 rubros distintos). Se compara cuánto separa cada representación los pares del mismo rubro de los de rubros distintos, con la *d* de Cohen:

| Representación | Coseno mismo rubro | Coseno otro rubro | Separación | *d* de Cohen |
|---|---|---|---|---|
| TF-IDF (lo que usa M2) | 0.421 | 0.019 | 0.402 | 2.68 |
| e5 crudo | 0.913 | 0.843 | 0.071 | 2.68 |
| **e5 centrado** | 0.439 | −0.002 | 0.441 | **2.99** |

- El e5 **crudo** separa igual que TF-IDF (*d* = 2.68) pero en un rango comprimido: todos los cosenos caen entre 0.84 y 0.91. Es una propiedad conocida de esta familia de modelos.
- **Centrar la media** (restar el embedding promedio y volver a normalizar) descomprime el rango y sube la separación a *d* = 2.99, un 11 % más que TF-IDF.
- Esto no usa etiquetas ni cortes: solo mide si la representación agrupa rubros. **No predice el resultado del experimento**, porque separar rubros no es lo mismo que ordenar candidatos para un proveedor.

## Decisión

Se agrega **M5**: M2 con una feature de texto densa, calculada con un modelo de embeddings pre-entrenado y congelado.

### La feature

`x_emb_cos`: coseno entre el embedding del ítem candidato y el perfil denso del proveedor. Se construye **igual que `x_texto_cos`**, cambiando solo el espacio vectorial:

1. Cada ítem se embebe a partir del mismo texto que ya usa el TF-IDF (`descripcion_item` + `cubso_descripcion`).
2. Los embeddings se centran con la media de los ítems **visibles antes del inicio del primer corte** y se renormalizan.
3. El perfil del proveedor es la suma de los embeddings de los ítems a los que ofertó, con el peso de la regla de atribución, sobre `interacciones_conocidas(t, regla)`, y se normaliza.
4. `x_emb_cos` es el producto punto entre el perfil normalizado y el ítem normalizado.

El paso 3 reusa la tabla `h` que `ml/features.py` ya arma as-of `t`, así que la disciplina temporal es exactamente la del `x_texto_cos` que ya está probado.

### El modelo de embeddings

- `intfloat/multilingual-e5-small`, 384 dimensiones, 12 capas, vocabulario de 250 037 piezas, arquitectura BERT con tokenizador XLM-RoBERTa. Se carga **desde la caché local, por ruta de snapshot y con `HF_HUB_OFFLINE=1`**: queda fijado al commit `614241f6` y no hay tráfico de red al correr (ADR-001, local-first).
- **Licencia MIT**, declarada en el README del propio snapshot. Es un artefacto con licencia propia, no un paquete de Python, así que no lo cubre el SBOM de `requirements.lock`: queda registrado acá, al lado de las condiciones de uso de las fuentes de datos (`docs/fase0/condiciones_uso.md`). Las dependencias que trae sí entran al SBOM (`sentence-transformers`, `transformers`, `tokenizers`, `safetensors`, `huggingface-hub`, todas Apache 2.0).
- **Congelado.** No se ajusta ni se reentrena con datos del proyecto. Nunca ve etiquetas.
- Se le pone el prefijo `query: ` a todos los textos, que es el uso documentado de e5 para similitud simétrica.
- `max_seq_length = 128`. La mediana de los ítems es 67 tokens y el percentil 95 es 131, así que trunca la cola larga y no el caso típico.
- El sha-256 de los pesos y el hash del snapshot quedan en `data/gold/embeddings/meta.json`.

### Por qué esto no es fuga

El modelo se entrenó con texto general de internet, fuera del proyecto y antes de los cortes. No vio ninguna etiqueta de este sistema: no sabe quién ofertó a qué. Es un diccionario de semántica del español, no un modelo ajustado a la tarea.

De hecho es **más limpio que el TF-IDF** en un punto: el TF-IDF tiene que ajustarse solo con ítems anteriores al primer corte para no filtrar vocabulario del futuro (`ml/texto.py`), mientras que un modelo congelado es independiente del corte por construcción. Lo único que sí se ajusta con datos del proyecto es la media del centrado, y por eso se calcula con la misma restricción que el TF-IDF: solo ítems visibles antes del primer corte.

### Las dos variantes que se prueban

| Modelo | Features | Qué pregunta responde |
|---|---|---|
| **M5a** | las 44 de M2 **+** `x_emb_cos` | ¿el embedding aporta algo que el TF-IDF no tiene? |
| **M5b** | las 44 de M2 con `x_texto_cos` **reemplazada** por `x_emb_cos` | ¿cuál de las dos representaciones es mejor, a solas? |

M5b es la comparación que de verdad enfrenta los dos paradigmas. M5a dice si son complementarios.

Los hiperparámetros son **los mismos de M2** (`num_leaves` y `min_data_in_leaf` del `resumen.json` de `m2`). No se corre una grilla nueva: si se ajustara la grilla para M5 y no para M2, la comparación quedaría sesgada a favor de M5.

### Criterio de adopción

Es **el mismo del ADR-007 para M3**, palabra por palabra, porque M5 ocupa esa casilla:

- Mejora el NDCG@10 de M2 en al menos **5 % relativo**, en al menos **3 de 4** cortes rodantes (C1–C4).
- El intervalo de confianza del 95 % (bootstrap por proveedor) de la diferencia **no incluye 0**.
- **No empeora más de 5 %** en el segmento de proveedores sin historial.

Se aplica por separado a M5a y a M5b. Si ninguna pasa, se reporta como resultado negativo y se queda M2, igual que pasó con M3.

### Lo que se reporta aunque no se adopte

- La ablación de la familia `embeddings` (quitar `x_emb_cos` de M5a) junto a la de `texto`, para poner las dos representaciones en la misma tabla.
- La importancia por ganancia de `x_emb_cos` y de `x_texto_cos` dentro de M5a. Si el embedding le come la ganancia al TF-IDF sin mover el NDCG@10, eso dice que miden lo mismo.
- El resultado en el segmento sin historial. Los proveedores fríos no tienen perfil de texto, así que ahí `x_emb_cos` es nula igual que `x_texto_cos`: **no se espera ninguna mejora en frío** y se declara de entrada para que no se lea como un fracaso del método.
- El costo: minutos de embebido y tamaño en disco, que son la contra práctica frente al TF-IDF (ADR-001).

## Consecuencias

- `ml/embeddings.py` y `make embeddings` son nuevos. Escriben `data/gold/embeddings/items_emb.npy` (706 214 × 384, float32, ~1.0 GB) y su `meta.json`.
- `x_emb_cos` se escribe en los parquet de features **pero no entra en `FEATURES`**, igual que las columnas de `ml/frio.py` no entran. Así M2 y todo lo de las Fases 2 y 3 se entrena con exactamente las mismas 44 columnas y se reproduce igual. Se verifica volviendo a correr `m2` y comparando su `resumen.json`.
- Regenerar las features con la columna nueva reescribe los 277 archivos. El contenido de las 44 columnas viejas no cambia, y eso se comprueba con el re-run de `m2`.
- `sentence-transformers` entra a `pyproject.toml` y al SBOM (H-13). Es la dependencia más pesada del proyecto después de torch, que ya estaba por M3.
- Límites que se declaran:
  - El modelo está congelado y es de dominio general. Un modelo ajustado a texto de contrataciones peruanas probablemente rendiría más, pero ajustarlo con datos del proyecto abre la puerta a la fuga y queda fuera de alcance.
  - El embebido tarda unas dos horas en CPU. Es costo de una sola vez, pero vuelve a pagarse si cambia el texto de los ítems.
  - `max_seq_length = 128` trunca el 5 % de los ítems más largos.
  - No se prueba un cross-encoder de reordenamiento. Exigiría una pasada del modelo por cada par proveedor × ítem y no cabe en el presupuesto de cómputo local.
