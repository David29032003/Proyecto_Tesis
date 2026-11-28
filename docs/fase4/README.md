# Fase 4: servicio seguro y piloto

Fecha: 2026-11-12. Sigue la hoja de ruta del informe de auditoría (sección 12): FastAPI, autenticación/autorización, Streamlit, exposure log, threat model, SBOM y backup/restore. El gate de salida es "piloto trazable y controles de seguridad aprobados". Las decisiones están en el ADR-012.

Es un **servicio de referencia local**, no un servicio expuesto: corre solo en `127.0.0.1`. El ADR-008 deja fuera del alcance de la tesis exponer recomendaciones por RUC, y esto lo respeta construyendo el camino completo sin publicar nada. Nada de esto cambia M2 ni los resultados de las fases anteriores.

## Cómo correrlo

```
pip install -r requirements.lock
uvicorn servicio.api:app --host 127.0.0.1 --port 8000     la API
streamlit run servicio/tablero.py                          el tablero (en otra terminal)
make test                                                  incluye las pruebas del servicio
python pipelines/sbom.py                                   regenera el SBOM
```

El servicio necesita el modelo M2 (`data/experimentos/m2/modelo_*.txt`) y las features de evaluación (`data/gold/features/evaluacion/`) ya construidos. Si no están, se generan con `make oro texto features m2`.

## Qué se construyó

Todo está en `servicio/`.

### El modelo servido es M2, el mismo de la evaluación

`servicio/recomendador.py` carga el M2 adoptado en la Fase 3 (regla v1) y ordena los candidatos de un lunes para un proveedor. Para cada lunes usa el modelo de su corte, entrenado solo con lo anterior al corte (ADR-010), así que **servir reproduce exactamente lo que se evaluó, sin fuga**. El conjunto de candidatos ya salió de `items_abiertos(t)` menos las reglas duras (ADR-006), calculado as-of el lunes. Las descripciones de los ítems se leen de la capa plata al momento de responder.

### Autenticación sin BOLA (ADR-008)

`servicio/auth.py`. El RUC no es una credencial: se emite un token aleatorio asociado a un `actor_id` y **toda consulta sale del token, nunca de un RUC en la petición**. No hay forma de pedir las recomendaciones de otro RUC. El token se guarda como sha-256, como una contraseña; el valor en claro se muestra una sola vez. La verificación de identidad real (clave SOL u otra) al emitir el token queda marcada como pendiente: solo hace falta antes de exponer, y eso está fuera del alcance.

### Registro de exposición (H-10)

`servicio/exposicion.py`. Cada lista servida escribe una fila por ítem en la tabla `exposicion`: fecha, actor, lunes, modelo, sha del modelo y posición. Es lo que faltaba para que un piloto pueda medir si la recomendación cambia la conducta del proveedor, y no solo si ofertó a algo que ya hacía (la limitación que las fases 2 y 3 declararon). También deja la traza de qué modelo sirvió cada recomendación (H-07).

### Onboarding de arranque en frío

`servicio/onboarding.py`. Un proveedor sin historial puede declarar su región. No cambia el modelo servido (M4 no se adoptó, ADR-011); solo guarda el dato que la Fase 3b midió como el más rentable (con la región declarada el NDCG@10 de los proveedores fríos sube catorce veces), para alimentar el piloto que lo mediría en línea.

### La API y el tablero

`servicio/api.py` (FastAPI) expone `/salud`, `/sesion`, `/recomendaciones`, `/exposicion` y `/onboarding`. `servicio/tablero.py` (Streamlit) es la vista del proveedor sobre esa API: entra su RUC, obtiene un token, elige un lunes y ve su top-N. El estado propio del servicio vive en una sola base DuckDB (`data/servicio/servicio.duckdb`), aparte de bronze, plata y oro.

### Controles de seguridad (H-13)

- **Modelo de amenazas** STRIDE en `threat_model.md`, con el foco en BOLA y el alcance local.
- **SBOM** en `SBOM.md` y `sbom.json` (CycloneDX), generado desde `requirements.lock` con `pipelines/sbom.py`: 105 paquetes, todos con licencia.
- **Escaneo de secretos:** el repositorio no guarda credenciales; lo único que aparece es el `password=key` del enlace público del portal, que no es una credencial personal.
- **Respaldo y restauración** en `backup_restore.md`, con la base del servicio cifrada porque el log de exposición revela a qué postuló cada RUC.

## Pruebas

`tests/unit/test_servicio.py` (13 pruebas). La autenticación, la exposición y el onboarding usan una base DuckDB temporal y no necesitan datos: cubren que el token devuelve su actor, que un token inválido, vencido o revocado no sirve, que no se guarda en claro, que la exposición escribe una fila por ítem y solo trae lo del actor, y que el onboarding valida la región. La prueba del recomendador se salta si faltan el modelo o las features.

## Gate de salida

| Pedía | Resultado |
|---|---|
| FastAPI con autenticación/autorización | Hecho. Token por actor, sin BOLA; el actor sale del token |
| Streamlit | Hecho. Tablero del proveedor sobre la API |
| Exposure log | Hecho. Una fila por ítem servido, con el modelo y su sha (H-10) |
| Threat model | Hecho. STRIDE, foco en BOLA (`threat_model.md`) |
| SBOM | Hecho. CycloneDX desde el lockfile, 105 paquetes (`SBOM.md`) |
| Backup/restore | Hecho. Qué se respalda y cómo se reconstruye (`backup_restore.md`) |
| No tocar las fases anteriores | El servicio solo lee oro y el modelo; M2 y los resultados no cambian |

## Lo que queda como limitación

- La emisión del token no verifica la identidad real; es una demo local. Antes de exponer hay que agregar esa verificación (ADR-008, ADR-012).
- El servicio sirve los lunes ya evaluados (65 fechas), porque reusa sus features. Servir una fecha cualquiera en vivo pediría calcular candidatos y features al momento; está fuera del alcance del piloto.
- El piloto es local y de un solo usuario; no hay HTTPS ni límite de tasa, que van antes de exponer.
- El log de exposición mide exposición, no conversión: medir si la recomendación cambia la conducta necesita datos del piloto en el tiempo, no offline.
