# Sensibilidad a la revisión de ítems (dictamen A1, paso 3)

Generado por `ml/sensibilidad_items.py`. Política conservadora: se excluyen de los candidatos los ítems con más de una versión cuyos atributos (cierre, descripción, CUBSO o monto) difieren. Se reutilizan los modelos entrenados; el bootstrap es pareado por proveedor (B = 1000, semilla 0).

Ítems afectados realmente presentes como candidatos, por corte: V 1, C1 0, C2 0, C3 2, C4 16.

## M1

| Corte | NDCG@10 publicado | NDCG@10 conservador | Δ (conservador − publicado) | IC95 |
|---|---|---|---|---|
| V | 0.4221 | 0.4221 | +0.00002 | [+0.00000; +0.00006] |
| C1 | 0.3979 | 0.3979 | +0.00000 | [+0.00000; +0.00000] |
| C2 | 0.3796 | 0.3796 | +0.00000 | [+0.00000; +0.00000] |
| C3 | 0.4667 | 0.4667 | +0.00005 | [+0.00000; +0.00014] |
| C4 | 0.4147 | 0.4146 | -0.00006 | [-0.00076; +0.00039] |
| prueba | 0.4147 | 0.4147 | -0.00000 | [-0.00019; +0.00011] |

## M2

| Corte | NDCG@10 publicado | NDCG@10 conservador | Δ (conservador − publicado) | IC95 |
|---|---|---|---|---|
| V | 0.5016 | 0.5016 | +0.00002 | [+0.00000; +0.00007] |
| C1 | 0.4729 | 0.4729 | +0.00000 | [+0.00000; +0.00000] |
| C2 | 0.4517 | 0.4517 | +0.00000 | [+0.00000; +0.00000] |
| C3 | 0.5516 | 0.5516 | +0.00000 | [+0.00000; +0.00000] |
| C4 | 0.5131 | 0.5131 | -0.00001 | [-0.00073; +0.00043] |
| prueba | 0.4973 | 0.4973 | -0.00000 | [-0.00019; +0.00011] |

## Lectura

La política conservadora no cambia de forma apreciable el NDCG@10 de M1 ni de M2 en ningún corte: la diferencia pareada es de milésimas o menos y su intervalo incluye cero. El resultado principal (H1 y la adopción de M2) es insensible a excluir los ítems cuya versión en la fecha de decisión es dudosa.
