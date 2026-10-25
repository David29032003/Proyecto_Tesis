# ADR-003: Separación entre Producto A (PAC) y Producto B (convocatoria abierta)

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

El diagrama original mezclaba dos productos que usan datos parecidos pero tienen otro instante de decisión, otra promesa al usuario y otra evaluación:

- **Producto A:** alerta temprana con el PAC. Le dice al proveedor "prepárate, esto probablemente se va a convocar".
- **Producto B:** oportunidad ya convocada y abierta. Le dice "evalúa postular ahora".

Lo verificado en la Fase 0 sobre el PAC:

- Trae solo la última versión. Cada proceso aparece una vez, con la versión y fecha de su última modificación.
- En el 6.9 % de los procesos enlazados, la convocatoria fue antes de esa fecha.
- Desde 2020 la fecha viene redondeada al mes.
- No trae CUBSO ni monto.
- Solo el 19.6 % de sus ítems llega a una convocatoria con el mismo texto.

## Decisión

- La tesis desarrolla y evalúa el **Producto B** (ver `docs/fase0/decision_producto.md`).
- El Producto A no se evalúa hacia atrás. Desde octubre de 2026 se guarda un snapshot del PAC cada mes. Con eso el Producto A se podrá evaluar en el futuro de forma honesta.
- Los dos productos nunca se mezclan en una misma tabla sin una columna `source_type` (`pac` o `convocatoria`) y un instante de visibilidad (`valid_from`, `observed_at`).
- El enlace PAC ↔ convocatoria se mide (tasa y calidad) como análisis aparte. No se usa como etiqueta del Producto B.

## Consecuencias

- El alcance de la tesis queda más chico y evaluable sin información futura.
- Se pierde, por ahora, la promesa de "avisar antes de que se convoque". Queda como trabajo futuro, con la ventaja de que los snapshots ya se estarán guardando.
- El asesor confirmó este alcance (2026-10-18). Cuando haya varios meses de snapshots del PAC, el Producto A se podrá evaluar desde octubre de 2026 en adelante.
