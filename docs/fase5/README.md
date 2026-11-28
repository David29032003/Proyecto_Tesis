# Fase 5: decisión de nube

Fecha: 2026-11-12. Sigue la hoja de ruta del informe de auditoría (sección 12): benchmark, costos, SLOs y ADR de migración. El gate es "solo se migra si un requisito medido justifica servicios gestionados". La decisión está en el ADR-013.

## Resumen

**Se sigue local. No se migra nada.** Ninguno de los cinco criterios del ADR-009 se cumple:

- La cadena completa de bronze a oro más la evaluación toma unos 30 minutos; el umbral era 2 horas.
- Bronze ocupa 1 GB; el umbral era 100 GB.
- La descarga es mensual y manual; no hace falta ejecución 24/7.
- El servicio de la Fase 4 es local y de un solo usuario (ADR-012); no se expone.
- Ninguna institución exige un entorno específico.

## Opciones y costos

Se compararon tres, como pide el ADR-009:

| Opción | Costo mensual estimado |
|---|---|
| Seguir local | 0 |
| VM o contenedor con el mismo stack (24/7) | ~20–40 USD |
| Servicios gestionados de AWS (S3, Athena/Glue, Lambda) | mayor y por consulta |

El detalle y los SLOs propuestos para un eventual servicio expuesto están en el ADR-013. La VM con el mismo stack sería el primer paso si algún día hace falta ejecución continua, porque cambia dónde corre el pipeline y no qué significa cada tabla (ADR-001).

## Cuándo se reabre

Cuando se cumpla al menos un criterio del ADR-009 —datos más grandes, necesidad de 24/7, o un servicio expuesto a usuarios externos—. Hasta entonces, el proyecto se reproduce en cualquier laptop sin costos de nube.
