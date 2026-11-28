# ADR-013: Decisión de nube — se sigue local

Estado: propuesto (2026-11-12), pendiente de confirmar con el asesor. Cierra la Fase 5.

## Contexto

El ADR-009 fijó cinco criterios medidos para migrar a la nube. La Fase 5 es la decisión: comparar opciones con costo estimado y decidir. Nada de la arquitectura original en AWS (`docs/referencias/arquitectura_original_aws.png`) se adopta sin que un requisito medido lo justifique (H-06, H-08).

## Lo medido (Fases 0 a 4)

| Criterio del ADR-009 | Umbral | Hoy | ¿Se cumple? |
|---|---|---|---|
| Tiempo de reconstrucción bronze→oro + evaluación | > 2 h | ~30 min la cadena completa; cargar bronze 2–3 min | No |
| Tamaño de los datos | > 100 GB | bronze 1 GB | No |
| Ejecución automática 24/7 | requerida | descarga mensual manual, sin servicio continuo | No |
| Varios usuarios o servicio expuesto | sí | servicio local de un usuario (ADR-012), no expuesto | No |
| Entorno exigido por la universidad | sí | no hay tal exigencia | No |

Ninguno se cumple.

## Opciones comparadas

| Opción | Qué sería | Costo mensual estimado | Cuándo convendría |
|---|---|---|---|
| **Seguir local** | Lo actual: una laptop, Parquet + DuckDB, servicio local | 0 | Mientras no se cumpla ningún criterio del ADR-009 |
| VM o contenedor con el mismo stack | El mismo código en una VM pequeña (2 vCPU, 8 GB) o un contenedor, para 24/7 | ~20–40 USD | Si hace falta ejecución continua sin depender de la laptop |
| Servicios gestionados de AWS | S3 + Athena/Glue + Lambda, como el diagrama original | Variable, mayor y con costo por consulta | Solo si los datos o los usuarios crecen mucho |

El costo no es el factor que decide hoy: ninguna opción de nube resuelve un problema que exista, porque ningún criterio se cumple. La VM sería el primer paso lógico (mismo stack, migración de dónde corre y no de qué significa cada tabla, como pide el ADR-001), no los servicios gestionados.

## SLOs propuestos para cuando haya piloto expuesto

No aplican al servicio local, pero quedan escritos para el día que se exponga:

- Disponibilidad del endpoint de recomendaciones: 99 % mensual.
- Latencia de una lista top-10: p95 < 2 s (hoy, en local, una lista se arma en bastante menos sobre features ya materializadas).
- Frescura de los datos: el snapshot servido no más viejo que el último mensual.
- Cobertura del log de exposición: 100 % de las listas servidas quedan registradas.

## Decisión

**Se sigue local.** No se migra nada. Se reevaluará cuando se cumpla al menos un criterio del ADR-009, y entonces la primera opción a comparar es la VM con el mismo stack, no los servicios gestionados.

## Consecuencias

- La tesis se reproduce en cualquier laptop, sin cuentas ni costos de nube (ADR-001).
- Si el asesor o una institución exigen un servicio expuesto o ejecución 24/7, se cumple un criterio y se reabre esta decisión con las tres opciones de arriba y costos reales del momento.
