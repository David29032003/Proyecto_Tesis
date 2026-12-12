# Punto 3 del dictamen: la población evaluada y la etiqueta de relevancia

Fecha: 2026-12-05. Responde a las observaciones sobre a quién se evalúa, cómo se reparte por segmento, con qué
peso se promedia, y en qué dirección sesga la etiqueta incompleta. Todas las cifras son de la evaluación corregida
(C1–C4), que no cambió respecto de la original (la corrección del punto 1 fue solo de entrenamiento).

## Qué población se evalúa (y cuál no)

La evaluación parte de los **proveedores que efectivamente ofertaron a algún candidato de ese lunes**. Es la única
población sobre la que se puede medir el orden entre oportunidades: a un proveedor que no ofertó no se le puede
comparar el ranking contra una conducta observada.

- **C1–C4: 26 000 consultas (proveedor × lunes), 11 499 proveedores únicos.**
- No debe confundirse con los **136 974 proveedores con RUC** que aparecen en los archivos de origen (Fase 1). Esa
  cifra es el universo de RUCs en las fuentes, no la población evaluable. Usarla como denominador mezclaría dos
  poblaciones: el que participó (evaluable) y el que no (no evaluable con este diseño).

Consecuencia para el texto del informe: el **título, el objetivo y las conclusiones deben hablar de "proveedores
participantes"** —los que ya postulan— no de las MYPE en general. El sistema, tal como se evalúa, ordena
oportunidades para quien ya entró al mercado; no se midió su efecto sobre quien nunca ha postulado.

## Reparto por segmento (C1–C4, modelo corregido)

### Por condición MYPE (as-of el lunes)

| Condición | Consultas | % | Proveedores únicos | M2 | M1 | M2−M1 |
|---|---|---|---|---|---|---|
| Sin información | 16 728 | 64.3 % | 8 136 | 0.4679 | 0.3903 | +0.0776 |
| MYPE acreditada | 7 792 | 30.0 % | 3 170 | 0.5433 | 0.4542 | +0.0891 |
| No MYPE por ventas | 1 480 | 5.7 % | 336 | 0.5877 | 0.4832 | +0.1045 |

### Por historial

| Historial | Consultas | % | Proveedores únicos | M2 | M1 | M2−M1 |
|---|---|---|---|---|---|---|
| Con historial | 24 149 | 92.9 % | 10 099 | 0.5345 | 0.4463 | +0.0882 |
| Sin historial | 1 851 | 7.1 % | 1 586 | 0.0120 | 0.0031 | +0.0090 |

Lecturas:

- **El segmento que domina es "sin información" de MYPE (64 %)**: la mayoría de los participantes no tiene una
  acreditación REMYPE con fecha anterior al lunes. La acreditación REMYPE exige una fecha; el "no MYPE por ventas"
  es una regla **indirecta** (excluye por monto adjudicado > 1 700 UIT), no una confirmación de condición.
- **Donde hay pocos datos es en el arranque en frío** (7.1 % de las consultas, y la base de NDCG es casi el azar):
  cualquier conclusión sobre ese segmento se apoya en 1 851 consultas y se trata aparte (M4, punto de confirmación
  C5). Los proveedores únicos sin historial (1 586) son casi uno por consulta: es gente que aparece una vez.
- El grupo regional "resto" es, en la práctica, "fuera de Lima/Callao". Por construcción (`pipelines/oro.py`,
  `perfil`) también caería ahí un proveedor **con historial pero sin un departamento principal identificable**
  (ofertas sin departamento registrado), porque no cae en "lima_callao". Pero ese caso es marginal: **18 de 41 757
  perfiles** en "resto" (0.04 %). Se aclara para no leer "resto" como una categoría contaminada; en los hechos es
  geográfica.

## Promedio por consulta frente a promedio por proveedor

Como el 53 % de los proveedores aporta una sola consulta (mediana 1, máximo 21), el promedio por consulta pesa más
a los proveedores activos (más lunes). Se reporta también el promedio dando **igual peso a cada proveedor**:

| | Por consulta | Por proveedor |
|---|---|---|
| M2 (C1–C4) | 0.4973 | 0.4746 |
| M1 (C1–C4) | 0.4147 | 0.3976 |
| M2 − M1 | +0.0826 (+19.9 %) | +0.0770 (+19.4 %) |

La ventaja de M2 sobre M1 se mantiene con los dos criterios de promedio (≈+19 %): la conclusión no depende de dar
peso por consulta o por proveedor.

## La dirección del sesgo de la etiqueta incompleta

La etiqueta es *positive-unlabeled*: un 1 significa "ofertó"; un 0 significa "no se observó oferta", no "no le
interesaba". El informe original (p. 29) afirmaba que esto **subestima** el recall real. Esa dirección no está
garantizada y se corrige.

Con etiquetas incompletas, la métrica observada puede quedar por encima o por debajo de la real:

- Si un ítem relevante **no observado** cae dentro del top-k, ocupa un lugar que la métrica cuenta como irrelevante
  y puede empujar fuera a un positivo observado: el recall observado sube respecto del real (p. ej. de 1/2 a 2/3).
- Si ese ítem queda fuera del top-k, no afecta a los positivos observados y el recall observado queda por debajo
  del real (p. ej. 1/3).

Las dos situaciones son compatibles con las etiquetas que tenemos, así que **no se afirma una dirección fija**. Lo
que sí se conserva es la distinción entre *falta de oferta* y *falta de interés*: un 0 no es evidencia de rechazo.
La redacción corregida dice que la evaluación mide el orden entre las oportunidades **observadas**, y que el valor
absoluto de recall/NDCG no es una estimación insesgada del recall verdadero, sin asignarle un signo.

## Afirmaciones que se ajustan en el manuscrito

- **Población:** título, objetivo y conclusiones pasan a referirse a proveedores participantes (los que ya
  postulan), no a las MYPE en general.
- **Denominador:** no se usa 136 974 como base de la evaluación; la base es 11 499 proveedores / 26 000 consultas
  en C1–C4.
- **Sesgo de recall:** se elimina la afirmación de que la etiqueta "subestima" el recall; se reemplaza por una
  sin dirección fija.
- **Ahorro de tiempo y efecto económico:** solo pueden presentarse como motivación, no como resultados, porque no
  se midieron. Se mueven a la justificación y se retiran de las conclusiones si estaban ahí como logros.

## Reproducir

Los conteos salen de `data/gold/consultas.parquet` (rol `evaluacion`, cortes C1–C4) y de los resultados por
consulta `data/experimentos/{m2,baselines}/por_consulta.parquet`, que traen `mype_estado`, `con_historial` y
`region` as-of cada lunes. El promedio por proveedor es el promedio, sobre proveedores, del NDCG@10 medio de cada
proveedor.
