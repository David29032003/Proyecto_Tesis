# Fase 7: BM25 y reordenamiento por diversidad

Fecha: 2026-11-27. Dos estudios que cierran cabos sueltos de la Fase 6, cada uno pre-registrado en su ADR (ADR-016 y ADR-017), escritos y guardados en git antes de correr. Nada de esto toca M2 ni los resultados de las fases anteriores: se verifica con el re-run de `make m2`.

## De dónde salen

**1. La conclusión sobre el texto estaba a medias.** La Fase 6 comparó el coseno TF-IDF contra los embeddings densos y encontró que lo léxico ganaba. Pero usó el TF-IDF más simple. Faltaba el método léxico fuerte, **BM25**, para poder afirmar que el coseno TF-IDF es de verdad la mejor representación y no solo mejor que los embeddings.

**2. La diversidad se medía y no se usaba.** Desde la Fase 2 se reportan `diversidad@10`, `gini` y `cobertura@10`, pero ningún modelo las optimiza. **MMR** es la forma clásica de meter diversidad sin tocar el modelo: una capa de reordenamiento sobre la lista de M2.

## Cómo correrlo

```
make texto       regenera tf-idf y agrega la matriz de pesos BM25 (~1 min)
make features    regenera los 277 archivos con la columna x_bm25 (~11 min)
make m6          M6a (M2 + x_bm25) y M6b (x_texto_cos reemplazada), con los hiperparametros de M2 (~15 min)
make m7          MMR sobre M2, barriendo lambda; no entrena nada (~3 min)
make reporte     docs/fase7/resultados.md
```

## 1. M6: BM25 frente al coseno TF-IDF (ADR-016)

BM25 es aritmética sobre las mismas matrices dispersas del TF-IDF: no agrega dependencias ni cómputo pesado, a diferencia de los embeddings de M5. Con el mismo vocabulario y la misma disciplina as-of, se probaron dos variantes con los hiperparámetros de M2.

**No se adopta ninguna**, y el verdadero resultado es la tabla de tres vías:

| Representación de texto, a solas | NDCG@10 en C1–C4 |
|---|---|
| Coseno TF-IDF (M2) | **0.4976** |
| BM25 (M6b) | 0.4900 |
| Embedding denso (M5b) | 0.4865 |

El coseno TF-IDF le gana a los dos. No solo lo denso pierde contra lo léxico: dentro de lo léxico, el método más sofisticado (BM25) también pierde contra el más simple. BM25 y el coseno TF-IDF correlacionan 0.961 —miden casi lo mismo—, así que sumar BM25 a M2 (M6a) aporta apenas +0.5 %, lejos del 5 % del criterio.

El estudio de representación del texto queda cerrado: para ordenar nomenclatura administrativa, el coseno TF-IDF ajustado al corpus es la mejor de las tres opciones probadas, y además la más barata.

## 2. M7: reordenamiento por diversidad con MMR (ADR-017)

MMR reordena el top-50 de M2 maximizando `λ·relevancia − (1−λ)·similitud con lo ya elegido`. No se le aplica el criterio de +5 % porque por construcción solo puede bajar el NDCG: se mide el canje.

| λ | NDCG@10 | relativa | diversidad@10 |
|---|---|---|---|
| 1.0 (M2) | 0.4976 | — | 0.517 |
| 0.9 | 0.4983 | +0.1 % | 0.540 |
| 0.8 | 0.4974 | −0.0 % | 0.565 |
| 0.7 | 0.4933 | −0.9 % | 0.592 |
| 0.5 | 0.4649 | −6.6 % | 0.666 |

El canje es favorable hasta λ = 0.7: la diversidad del top-10 sube un 14 % cediendo menos de 1 % de NDCG@10. Con λ = 0.9 el NDCG hasta sube un poco, porque quitar un par de casi-duplicados no le quita relevancia a la lista. MMR queda como **capa opcional**: el modelo servido por defecto sigue siendo M2 (o M4 en frío), porque cuánta diversidad meter es una decisión de producto.

El Gini de exposición entre proveedores casi no se mueve, como se anticipó en el ADR-017: MMR diversifica dentro de una lista, no reparte la exposición entre listas.

## Qué cambió en el proyecto

- `ml/texto.py`: agrega `items_bm25.npz` e `items_counts.npz`. El `items_tfidf.npz` queda byte-idéntico (se verifica con su sha-256), así que M1 y M2 no se tocan.
- `ml/features.py`: `x_bm25` se escribe en los parquet pero **no entra en `FEATURES`**, igual que `x_emb_cos`. M2 se reproduce idéntico (713 valores iguales en `make m2-igual`).
- `ml/mmr.py`: nuevo, el reordenamiento. `ml/experimento.py`: pasos `m6` y `m7`. `ml/reporte.py`: `fase7()`.
- No hay dependencias nuevas: BM25 y MMR son álgebra sobre lo que ya producía scikit-learn.

## Gate de salida

| Pedía | Resultado |
|---|---|
| Cerrar el estudio de representación del texto con BM25 | Hecho. TF-IDF (0.4976) > BM25 (0.4900) > embedding (0.4865); ni M6a ni M6b se adoptan |
| Medir el canje de una capa de diversidad | Hecho. MMR con λ = 0.7: +14 % de diversidad por −0.9 % de NDCG@10; queda como capa opcional |
| No tocar M2 ni las fases anteriores | Los 713 valores de `m2/resumen.json` salieron idénticos |
