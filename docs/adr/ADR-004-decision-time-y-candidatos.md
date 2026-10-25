# ADR-004: decision_time y fuente de candidatos

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

Para evaluar sin fuga de información hay que decir en qué instante se recomienda (`decision_time`) y qué ítems eran visibles en ese instante (H-04).

El archivo de convocatorias solo trae procesos que terminaron adjudicados. Usarlo como universo de candidatos condiciona el conjunto a un resultado futuro (H-12).

Lo verificado en la Fase 0:

- El 100 % de los ítems está Contratado, Consentido o Adjudicado.
- El 11 % de las convocatorias son reconvocatorias. En el archivo de convocatorias solo el 5.5 % tiene visible la convocatoria anterior: las desiertas o nulas no están ahí.
- El 87.4 % de los ítems tiene fecha de presentación de ofertas. Las contrataciones directas no la tienen.
- La ventana entre convocatoria y presentación dura 11 días en la mediana (percentil 25: 5 días; percentil 90: 35 días).
- Usando solo convocatorias adjudicadas, cada lunes hay en la mediana unos 2 400 ítems abiertos (1 800 de bienes y servicios).
- Desiertos (121 053 ítems) y nulos (51 399 ítems) están en bronze (snapshot 2026-10-18). Casi no se cruzan con las adjudicadas (menos del 0.2 %). Con ellos, la convocatoria anterior de una reconvocatoria queda visible en el 97.7 % de los casos.
- Con desiertos y nulos, la mediana de ítems de bienes y servicios abiertos cada lunes sube de 1 824 a 2 575. Cerca de 3 de cada 10 candidatos terminaron desiertos o anulados.

## Decisión

- **Producto B:** `decision_time` = cada lunes 00:00 (hora de Lima). `query_id = (actor_id, lunes)`.
- **Candidatos de una consulta:** ítems de bienes y servicios de procesos competitivos con `fecha_convocatoria <= t < fecha_presentacion_propuesta`.
  - La fuente de candidatos (`candidate_source`) es la unión de convocatorias adjudicadas, desiertos y nulos.
  - Cada candidato guarda de qué archivo y snapshot salió.
- **Etiqueta:** el proveedor presentó oferta al ítem (fuente: ofertantes). "Ganó" (fuente: adjudicaciones) es otro nivel.
  - La fuente de etiquetas (`label_source`) es distinta de la fuente de candidatos.
  - Que un ítem sea candidato no depende de su etiqueta.
- **Features:** solo información con fecha anterior a `t`. Por ejemplo, el historial del proveedor cuenta ofertas en ítems convocados antes de `t`, y nunca usa la adjudicación de un ítem que todavía no cerró.
- Prueba obligatoria en la Fase 1: ninguna fila de candidatos, features o perfil usa una fecha mayor que su `decision_time`.

## Consecuencias

- Lo cancelado y lo que seguía en marcha al corte no está en ninguna fuente. Es el sesgo residual de H-12 y queda como limitación declarada.
- Los ítems sin fecha de presentación (contratación directa y algunos regímenes antiguos) no entran como candidatos.
- Las últimas semanas antes de cada snapshot están incompletas, porque los ítems recién convocados todavía no se adjudican. Se deja un periodo de embargo al final de cada corte, que se define en la Fase 2.
