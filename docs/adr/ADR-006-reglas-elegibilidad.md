# ADR-006: Fuente y vigencia de las reglas de elegibilidad

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

Antes de rankear hay que quitar las oportunidades imposibles para un proveedor (H-05). Una regla dura solo vale si su dato existe para la fecha de la decisión.

Lo verificado en la Fase 0:

- **RNP:** no hay descarga masiva de vigencia de inscripción, capítulos ni capacidad de contratación. Solo existe la conformación jurídica (socios y representantes), con el estado actual. La constancia del RNP se consulta por RUC.
- **Sanciones:** están en bronze (3 CSV, snapshot 2026-10-18). Aunque el portal dice que son vigentes, traen una ventana móvil de 4 años: incluyen las sanciones que terminaron en los últimos 4 años, con fecha de inicio y de fin. Así se puede saber quién estaba impedido de contratar en cualquier fecha desde octubre de 2022. No aparecen las sanciones anuladas o suspendidas por el Tribunal. Solo el 0.04 % de las ofertas se hizo durante una inhabilitación.
- La columna `REGISTRO` del archivo de proveedores (bienes, servicios, obras, consultor) solo existe para los que ganaron algo.
- La ubicación del ítem y del proveedor sí está, pero la distancia no impide postular.

## Decisión

Cada regla se registra con `rule_id`, `fuente`, `vigencia`, `version`, `tipo` (dura o blanda) y `reason_code`. Se clasifican en tres grupos.

1. **Duras y verificables as-of con los datos actuales:**
   - El ítem está abierto en `t` (ADR-004).
   - El proceso es competitivo (no es contratación directa, convenio ni contratación internacional).
   - El objeto es bien o servicio.
   - El proveedor no está impedido de contratar en `t`: inhabilitación del Tribunal, multa con suspensión o mandato judicial, según las fechas de inicio y fin de los CSV de sanciones. Se aplica solo a decisiones desde octubre de 2022, cuatro años antes del corte del snapshot, lo que cubre validación (2025) y prueba (2026). Para fechas anteriores no se aplica y se declara.
2. **Duras, pero no verificables as-of:**
   - Inscripción vigente en el RNP y capítulo habilitado. No hay descarga masiva ni historia, así que no se aplica en ningún periodo.
3. **Señales blandas, que entran al ranker y no filtran:**
   - Distancia o región.
   - Monto del ítem frente al historial de montos del proveedor.
   - Tipo de registro del proveedor, cuando existe.

La misma versión de reglas se usa en evaluación y en servicio. La lista vive en un archivo versionado (`rules/v1`, en la Fase 3).

## Consecuencias

- La única regla dura a nivel de proveedor es la de sanciones, y solo desde octubre de 2022. Puede quedar algún candidato inviable por RNP, o por una sanción anterior a esa fecha; es una limitación declarada.
- Las sanciones anuladas por el Tribunal desaparecen del listado. Si se anularon después de `t`, la regla deja pasar a un proveedor que en `t` sí estaba impedido. Es un efecto pequeño y se declara.
- No se inventan filtros duros sin fuente, como "solo en su región".
- Si más adelante se consigue la constancia RNP por RUC, entra como fuente nueva con su propia vigencia.
