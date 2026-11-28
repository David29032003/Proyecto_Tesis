# ADR-012: Servicio de referencia local, autenticación y registro de exposición

Estado: propuesto (2026-11-12), pendiente de confirmar con el asesor.

## Contexto

La hoja de ruta de la auditoría (sección 12) pone la Fase 4 como "servicio seguro y piloto": FastAPI, autenticación/autorización, Streamlit, exposure log, threat model, SBOM y backup/restore, con gate "piloto trazable y controles de seguridad aprobados".

Hay una tensión con el ADR-008, que dice que la tesis no incluye API ni tablero y que los resultados se entregan como evaluación offline. El ADR-008 no prohíbe construir el servicio: lo que descarta es **exponer** recomendaciones por RUC sin autenticación. Su preocupación concreta es BOLA (que conocer un RUC dé acceso a lo de ese RUC) y los datos personales de las personas naturales (RUC 10).

El ADR-009 refuerza lo mismo desde el otro lado: uno de los criterios para migrar a la nube es "un servicio expuesto a usuarios externos". Mientras no se exponga, se sigue local.

## Decisión

Se construye el servicio de la Fase 4 como **implementación de referencia local**, no como producción ni como servicio expuesto:

- Corre solo en `127.0.0.1`. No se publica en internet. Así se respeta el ADR-008 (no se expone) y no se dispara el criterio del ADR-009 (servicio expuesto).
- **El modelo servido es M2 con la regla v1**, el mismo adoptado en la Fase 3 y medido en la evaluación. Para un lunes se usa el modelo de su corte, de modo que servir reproduce exactamente lo evaluado, sin fuga.
- **Autenticación por token (ADR-008).** Se emite un token aleatorio asociado a un `actor_id`; toda consulta sale del token, nunca de un RUC en la petición. No hay forma de pedir lo de otro RUC: no existe BOLA. El token se guarda como sha-256. La verificación de identidad real (clave SOL u otra) en el momento de emitir el token queda **marcada como pendiente**, porque solo hace falta antes de exponer y eso está fuera del alcance de la tesis.
- **Registro de exposición (H-10).** Cada lista servida escribe una fila por ítem con fecha, actor, lunes, modelo, sha del modelo y posición. Es lo que faltaba para que un piloto pueda medir si la recomendación cambia la conducta, y no solo si el proveedor ofertó a algo que ya hacía.
- **Onboarding de arranque en frío.** Un proveedor sin historial puede declarar su región. No cambia el modelo servido (M4 no se adoptó, ADR-011); solo guarda el dato que la Fase 3b midió como el más rentable, para el piloto.
- **Controles de seguridad:** modelo de amenazas STRIDE (`docs/fase4/threat_model.md`), SBOM generado desde el lockfile (`docs/fase4/SBOM.md`, `pipelines/sbom.py`), escaneo de secretos y respaldo/restauración (`docs/fase4/backup_restore.md`). Cierra H-13.
- El estado propio del servicio vive en una sola base DuckDB (`data/servicio/servicio.duckdb`), aparte de bronze, plata y oro.

## Consecuencias

- El servicio demuestra el camino completo (autenticación, recomendación, exposición, onboarding) sin exponer nada ni tocar los resultados de las fases anteriores.
- Si alguna vez se expone a usuarios externos, se cumple el criterio del ADR-009 y antes hay que: verificar identidad al emitir el token, poner HTTPS y límite de tasa, firmar los artefactos del modelo y repetir el SBOM y el escaneo de secretos.
- Quedan como dependencias nuevas del proyecto `fastapi`, `uvicorn`, `streamlit` y `requests`, fijadas en `requirements.lock`.
- **Para el asesor:** confirmar que el servicio local de referencia es aceptable dentro del alcance del ADR-008, entendido como "no se expone", y que la verificación de identidad queda declarada como pendiente y no implementada.
