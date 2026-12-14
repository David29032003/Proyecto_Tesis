# Incidencia del sesgo por revisión de ítems (dictamen A1)

Generado por `pipelines/incidencia_items.py` sobre `data/silver/plata.duckdb`.

Cada fuente tiene una sola captura (convocatorias 2026-10-02; nulos y desiertos 2026-10-18), de modo que la discrepancia entre versiones solo aparece cuando un mismo ítem está en más de una fuente. La versión que `silver` conserva (prioridad convocatorias > nulos > desiertos, luego la captura más reciente) puede traer un atributo distinto del de la fuente alternativa.

## Global (todos los ítems candidatos)

| Medida | Ítems |
|---|---|
| Ítems candidatos (distintos) | 706,215 |
| Con más de una versión | 175 |
| …difieren en fecha de cierre | 160 |
| …difieren en descripción | 94 |
| …difieren en CUBSO | 1 |
| …difieren en monto referencial | 152 |
| …difieren en estado | 173 |
| …difieren en entidad | 0 |

## Candidatos realmente evaluados, por corte

Afectado = el ítem aparece en más de una versión y difieren su cierre, su descripción, su CUBSO o su monto (los atributos que entran en la candidatura o en las características).

| Corte | Candidatos evaluados | Afectados | % |
|---|---|---|---|
| C1 | 11,341 | 0 | 0.000 % |
| C2 | 13,204 | 0 | 0.000 % |
| C3 | 8,183 | 2 | 0.024 % |
| C4 | 13,835 | 16 | 0.116 % |
| C5 | 7,974 | 79 | 0.991 % |
| V | 12,823 | 1 | 0.008 % |

## Lectura

De los 706,215 ítems candidatos, solo 175 tienen más de una versión (≈ 0.025 %). Entre los candidatos realmente usados en la evaluación, los afectados son una fracción de milésimas por corte. El sesgo por revisión de ítems, en la parte que las capturas permiten medir, no mueve de forma apreciable la población evaluada.

Lo que estas capturas **no** permiten medir es el caso en que una única captura tardía refleje el estado final de un atributo que evolucionó después de la fecha de decisión (una descripción editada o un cierre prorrogado dentro de la misma fuente). Eso se declara como limitación en `docs/correccion/disponibilidad_items.md` y obliga a reformular las afirmaciones absolutas del manuscrito.
