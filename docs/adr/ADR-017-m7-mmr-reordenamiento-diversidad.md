# ADR-017: M7, reordenamiento por diversidad con MMR

Estado: propuesto (2026-11-27). **Escrito y guardado en git antes de correr el experimento.**

## Contexto

Toda la escalera, de M0 a M6, compite en lo mismo: ordenar los candidatos por relevancia y ganar NDCG@10. Pero el protocolo mide, desde la Fase 2, un segundo grupo de métricas que hasta ahora solo se reportó y nunca se usó: la **concentración y diversidad del top-10** (H-10). M2 tiene una `diversidad@10` de 0.517 (grupos de rubro distintos entre los diez primeros) y un `gini_items@10` de 0.594: la exposición está concentrada en pocos ítems.

Hay una razón de producto para que esto importe. Si a un proveedor se le muestran diez convocatorias y ocho son casi el mismo bien, la lista es redundante aunque cada ítem sea relevante. El riesgo es real en este dominio: las entidades convocan el mismo bien muchas veces (cómputo, útiles, servicios de limpieza), así que un ranker puro de relevancia tiende a llenar el top con variantes del mismo rubro. La métrica estándar para atacar esto no es un modelo nuevo, sino una **capa de reordenamiento** sobre la lista que ya produjo M2.

El método clásico es **MMR** (*Maximal Marginal Relevance*, Carbonell y Goldstein, SIGIR 1998). En cada posición elige el candidato que maximiza un balance entre su relevancia y su parecido con lo ya elegido:

`MMR(i) = λ · rel(i) − (1 − λ) · max_{j ∈ seleccionados} sim(i, j)`

donde `rel(i)` es el puntaje de M2 y `sim(i, j)` es la similitud de texto entre los ítems `i` y `j`. Con `λ = 1` no se reordena nada (se recupera M2); al bajar `λ` se penaliza la redundancia y entra diversidad.

## Decisión

Se agrega **M7**: una capa de reordenamiento MMR sobre el top de M2. No es un modelo de la escalera, es un post-procesamiento del orden de M2.

### Cómo se construye

1. Para cada consulta se toman los candidatos ordenados por el puntaje de M2 y se consideran los **primeros 50** (más allá del 50 ya no entran al top-10 por ninguna λ razonable, y limitar el conjunto mantiene el reordenamiento barato).
2. `rel(i)` es el puntaje de M2, escalado a `[0, 1]` dentro de la consulta (min–max), para que sea comparable con la similitud.
3. `sim(i, j)` es el coseno TF-IDF entre los dos ítems, que ya está en `data/gold/texto/items_tfidf.npz`. No se usa nada nuevo.
4. Se arma la lista de forma voraz: el primero es el de mayor `rel`; cada siguiente maximiza el MMR contra los ya elegidos.
5. Se reordena solo el top; el resto de la lista queda como lo dejó M2.

### Por qué NO se le aplica el criterio del ADR-007

MMR **no puede** mejorar el NDCG@10: por construcción solo sacrifica relevancia para ganar diversidad (con `λ = 1` iguala a M2, y con `λ < 1` solo puede bajar). Aplicarle el criterio de «+5 % de NDCG en 3 de 4 cortes» sería un hombre de paja: se pre-registra que **va a perder NDCG**, y eso no es el punto.

Lo que se mide es el **canje**: cuánta diversidad se compra por cada punto de NDCG que se cede. La pregunta pre-registrada es si existe un `λ` que suba la diversidad de forma apreciable con una caída de NDCG@10 **menor al 5 % relativo** (el mismo margen que el resto del proyecto usa como «no empeora»). Si lo hay, MMR es una opción de producto defendible; si cualquier ganancia de diversidad cuesta más de 5 % de NDCG, se reporta que el canje no vale y se queda M2 puro.

### Lo que se mide, pre-registrado

Se barre `λ ∈ {1.0, 0.9, 0.8, 0.7, 0.5}` y, en los cortes de prueba C1–C4, se reporta para cada λ:

- `ndcg@10` y su caída relativa frente a M2 (λ = 1), con intervalo bootstrap por proveedor.
- `diversidad@10`, `cobertura@10`, `gini_items@10` y `novedad@10`, con el mismo cálculo de la clase `Exposicion` que ya usa el resto del proyecto.

El resultado es una curva de canje relevancia–diversidad. Se declara de antemano la forma esperada: NDCG@10 que baja y diversidad que sube, las dos de forma monótona al bajar λ. Lo que no se sabe, y es lo que se mide, es la pendiente: si la diversidad sube rápido mientras el NDCG casi no se mueve, hay un λ útil; si bajan a la par, no.

### Criterio de «adopción»

M7 no reemplaza a M2 como modelo. Se reporta como **opción de reordenamiento**: se señala el `λ` con mayor diversidad cuya caída de NDCG@10 se mantenga por debajo del 5 % relativo en los cuatro cortes, si existe. Si ninguno lo cumple, se reporta que el canje no compensa. En los dos casos el modelo servido sigue siendo M2 (o M4 en frío): MMR queda como una capa opcional documentada, no como parte del enrutador por defecto, salvo que el canje sea claramente favorable.

## Consecuencias

- `ml/mmr.py` (nuevo) implementa el reordenamiento, y `ml/experimento.py` gana el paso `m7`. No se entrena nada: se leen los puntajes de M2 ya calculados y la matriz TF-IDF ya existente.
- **No agrega dependencias ni cómputo pesado.** Es álgebra sobre matrices dispersas; el barrido de las cinco λ sobre C1–C4 corre en minutos.
- MMR es un reordenamiento determinista: con `λ` fijo y el desempate por `item_key` del resto del proyecto, la lista es reproducible.
- Límites que se declaran:
  - La diversidad se mide con los grupos de rubro, que es la misma señal que usa `sim`. Subir la diversidad de rubro es, en parte, optimizar directo la métrica; se reporta también `cobertura@10` y `gini`, que no dependen de los grupos, para no engañarse.
  - MMR mejora la lista de un proveedor (diversidad intra-lista); no cambia la concentración entre proveedores salvo de rebote. El efecto sobre `gini_items@10` es un resultado, no un objetivo directo.
  - El reordenamiento es sobre el top-50 de M2; un ítem relevante que M2 dejó en la posición 60 no entra. Esto es deliberado: MMR corrige redundancia, no errores de relevancia de M2.
