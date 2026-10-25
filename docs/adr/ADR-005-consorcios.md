# ADR-005: Consorcios y atribución

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

Un consorcio postula con un código del SEACE (6 o 7 dígitos), no con un RUC. Si se ignora, se pierde historial de las empresas que lo forman. Si se reparte mal, se infla el historial individual (H-02).

Lo verificado en el EDA y en la Fase 0:

- El 17 % de las ofertas y el 19 % de las adjudicaciones son de consorcios.
- Hay 275 215 códigos de consorcio con 1.04 ofertas en promedio: casi todos se arman para un solo proceso.
- Los consorcios pesan poco en bienes (3 % de las ofertas) y en servicios (17 %), y mucho en obras y consultoría de obras (cerca de la mitad).
- La lista de integrantes por año (`CONOSCE_CONSORCIO<año>_0.xlsx`) está en bronze (snapshot 2026-10-18): 100 837 consorcios, con una mediana de 2 integrantes. El 99.8 % de los RUC de integrantes pasa el dígito verificador.
- Esa lista solo trae los consorcios que ganaron. Cubre el 99.9 % de las adjudicaciones a consorcios, pero solo el 36 % de las ofertas de consorcios.

## Decisión

- El consorcio es un actor aparte (`consortium_id` = código SEACE). No es usuario del recomendador: no se le recomienda nada.
- En plata se arma una tabla puente consorcio ↔ integrante (`consortium_id`, `ruc_integrante`, `anio`, `fuente`, `snapshot`) desde los archivos de integrantes.
- **Regla de atribución v1:** una oferta de un consorcio no cuenta como oferta individual de sus integrantes, ni en las etiquetas ni en el historial principal.
- **Regla v2, para análisis de sensibilidad:** cada integrante recibe la interacción con un nivel propio ("participó en consorcio") y menor peso. Se compara con la v1 para ver si cambia el resultado.
- Cada interacción en oro guarda `attribution_rule` con la versión de la regla usada.

## Consecuencias

- La tabla puente es completa para "ganó" y parcial para "postuló". Con la regla v1 esto no afecta las etiquetas. En el análisis de sensibilidad (v2) solo se puede repartir el 36 % de las ofertas de consorcios, y eso se declara.
- Con el alcance de bienes y servicios el efecto de los consorcios es menor que en obras.
- Las MYPE que solo participan en consorcios quedan con poco historial individual con la regla v1. El análisis de sensibilidad mostrará cuánto importa.
