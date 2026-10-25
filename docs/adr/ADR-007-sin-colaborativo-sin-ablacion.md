# ADR-007: Sin modelo colaborativo avanzado sin ablación positiva

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

El diagrama original suponía un recomendador híbrido con filtrado colaborativo. El EDA muestra que ese supuesto no se sostiene a nivel de ítem (H-03):

- Ningún ítem se repite: cada convocatoria es nueva, así que todos los candidatos son ítems fríos.
- La matriz proveedor × ítem tiene una densidad de 0.002 %, y el 42 % de los proveedores postuló una sola vez.
- El historial sí predice a nivel de rubro y de entidad. Entre los proveedores con historial, el 60 % de las ofertas de 2025 fue a un rubro CUBSO donde ya habían postulado, y el 60 % a una entidad conocida.
- El 55 % de las ofertas es en el propio departamento del proveedor.

## Decisión

Los modelos se prueban en orden y cada uno debe ganarle al anterior:

- **M0:** popularidad segmentada y recencia (piso de comparación).
- **M1:** contenido. Usa rubro CUBSO, texto (TF-IDF), entidad, región y monto, con el perfil as-of del proveedor.
- **M2:** LightGBM con LambdaRank, sobre features proveedor × ítem (incluye "ya postuló a este rubro o entidad").
- **M3:** LightFM, two-tower o embeddings. Solo se adopta si pasa este criterio, fijado antes de ver resultados:
  - Mejora el NDCG@10 de M2 en al menos 5 % relativo, en al menos 3 de 4 cortes rodantes.
  - El intervalo de confianza del 95 % (bootstrap por proveedor) de la diferencia no incluye 0.
  - No empeora más de 5 % en el segmento de proveedores sin historial.

Cada familia de atributos se evalúa por ablación (quitándola y midiendo la pérdida).

## Consecuencias

- La primera versión no depende de IDs de ítem, así que funciona con ítems nuevos.
- El colaborativo se usa como señal de rubro y entidad dentro de M1 y M2, no como modelo aparte.
- Si M3 no pasa el criterio, se reporta como resultado negativo. También es un hallazgo de la tesis.
