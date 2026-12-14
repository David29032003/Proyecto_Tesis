# Equivalencia del piloto diario (dictamen F2)

Generado por `ml/equivalencia_f2.py` (`make equivalencia-f2`). Corte C1 reevaluado con 39 fechas de decision; M2.

- Lunes: NDCG@10 medio = 0.4729 (6500 consultas).
- Otras fechas: NDCG@10 medio = 0.4775 (13000 consultas).
- Diferencia (otras $-$ lunes) = +0.0045. Proveedores distintos: 7507.

## TOST con margen $\pm$0.02

- IC90 de la diferencia (bootstrap por proveedor, B=10000): [-0.0044, +0.0134].
- IC95: [-0.0059, +0.0151].
- IC90 contenido en $(-0.02, +0.02)$: **si**.
- p de la prueba de equivalencia (lado mas desfavorable): **0.0024**.

**Lectura.** A ese margen se sostiene la equivalencia: decidir los lunes no cambia la calidad de forma relevante. El margen de $\pm$0.02 se fijo despues de ver los datos (post-hoc), asi que la conclusion vale para ese umbral y no para uno mas estrecho.
