# Modelo de amenazas del servicio (Fase 4)

Fecha: 2026-11-12. Cubre el servicio de referencia local (`servicio/`): la API de FastAPI, el tablero de Streamlit y el almacén DuckDB. Sigue el enfoque STRIDE y pone el foco en lo que el ADR-008 ya había marcado como el riesgo central: que conocer un RUC no debe dar acceso a las recomendaciones de ese RUC (BOLA, OWASP API Security).

## Alcance y supuestos

- El servicio corre **solo en local** (`127.0.0.1`), no se expone a internet. Es la implementación de referencia y el piloto que pide la hoja de ruta, no un servicio en producción (ADR-001, ADR-009).
- Los datos que sirve son los mismos de la evaluación offline: capa oro y modelo M2, ya construidos. El servicio no escribe en `data/bronze`, `data/silver` ni `data/gold`; su único estado propio es `data/servicio/servicio.duckdb`.
- No hay datos personales nuevos: las recomendaciones son por `actor_id` (RUC), y el servicio no muestra nombres. El log de exposición guarda RUC, fecha e ítems, no personas.

## Activos a proteger

1. La correspondencia entre un proveedor y lo que se le recomienda (no debe filtrarse a otro proveedor).
2. El log de exposición (traza del piloto; su integridad sostiene cualquier medición posterior).
3. La región declarada en el onboarding.
4. La integridad del modelo y de las features servidas (que lo servido sea lo evaluado).

## STRIDE

| Amenaza | Escenario | Mitigación en esta fase | Riesgo residual |
|---|---|---|---|
| **S**poofing (suplantación) | Alguien pide las recomendaciones de un RUC que no le pertenece. | El token se emite por `actor_id` y toda consulta sale del token, nunca de un RUC en la petición. No hay parámetro de RUC que pedir. | La emisión del token no verifica la identidad real (demo). Es el punto donde, antes de exponer, iría la clave SOL o firma. Declarado, no resuelto. |
| **T**ampering (alteración) | Se modifica el modelo o las features para cambiar lo que se sirve. | El registro de exposición guarda el sha-256 del modelo servido (H-07, H-10). La capa oro guarda su `run_id` y sus hashes. | Sin firma de artefactos; la integridad se verifica por hash, no criptográficamente. |
| **R**epudiation (repudio) | No se puede reconstruir qué se le mostró a quién. | Cada lista servida escribe una fila por ítem en `exposicion` con `ts`, actor, lunes, modelo y posición. | El reloj es el de la máquina local; no hay sello de tiempo externo. |
| **I**nformation disclosure (fuga) | Un proveedor ve datos de otro, o se exponen datos personales. | El actor sale del token (sin BOLA). No se sirven nombres ni RUC de terceros; solo ítems públicos de convocatorias. El token se guarda como sha-256, no en claro. | Si la base local se copia, el log de exposición revela a qué postuló cada RUC. Mitiga el alcance local y el respaldo cifrado (ver `backup_restore.md`). |
| **D**enial of service | Muchas peticiones agotan la máquina. | Alcance local y de un solo usuario; `n` acotado a 50; el modelo y las features se cargan una vez (caché). | Sin límite de tasa. No es crítico en local; se agrega antes de exponer. |
| **E**levation of privilege | Un token obtiene más de lo suyo. | El token solo da acceso a los endpoints del propio actor; no hay rol de administrador en el servicio. | — |

## Lo que falta antes de exponer (fuera del alcance de la tesis)

Si alguna vez se expone el servicio a usuarios externos, se cumpliría un criterio del ADR-009 (servicio expuesto) y antes habría que:

1. Verificar la identidad en la emisión del token (clave SOL u otro), que es lo único que el ADR-008 deja marcado como pendiente.
2. Poner HTTPS, límite de tasa y registro de acceso.
3. Firmar los artefactos del modelo, no solo hashearlos.
4. Repetir el SBOM y el escaneo de secretos en cada despliegue (H-13).

## Escaneo de secretos (H-13)

El repositorio no guarda credenciales: el servicio no usa claves de API, los tokens se generan en el momento con `secrets.token_urlsafe` y se guardan como sha-256. Los datos son públicos. No hay archivos `.env` ni claves en el código. Se revisó con una búsqueda de patrones de secretos antes de cerrar la fase.
