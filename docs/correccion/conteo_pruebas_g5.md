# Conteo de pruebas (dictamen G5)

> Corrección honesta del número de pruebas y de cuántas requieren datos. El PDF declara 91 y el clon del dictamen
> recopiló 92 (62 pasaban, 29 se omitían, 1 deseleccionada); ambos son **anteriores** a las correcciones. El conteo
> reproducible actual es el de abajo. El log completo está en `pytest_g5.log` / `pytest_g5.xml`
> (`python -m pytest -rA --junitxml=docs/correccion/pytest_g5.xml`).

## 1. Conteo reproducible actual (2026-12-13)

```
python -m pytest -q
→ 101 passed, 1 deselected
```

- **102 pruebas recopiladas** en total.
- **101 seleccionadas, 101 pasan, 0 fallan.**
- **1 deseleccionada por defecto:** `tests/integracion/test_determinismo.py` (marcada `lento`, reconstruye plata
  desde bronze; tarda ~10 min). Se corre aparte con `make test-determinismo` o `python -m pytest -m lento`.

El número subió respecto del PDF porque las correcciones **añadieron** pruebas de regresión del propio dictamen
—entre otras, revisión de ítems as-of (A1, 3) y la paridad servicio↔evaluación (G3, 1)—. **Actualizar la
conclusión 10 (p. 54) al conteo vigente: 102 recopiladas, 101 pasan, 1 `lento` deseleccionada por defecto.**

## 2. Cuántas requieren datos regenerables

En este repositorio los datos están presentes, así que **todo corre y pasa**. En un clon limpio, sin regenerar la
capa de datos, las pruebas que dependen de ella se **omiten** (es lo que midió el clon del dictamen: 29 omitidas).
Clasificación estructural de la suite:

| Archivo | Nº | Requiere datos | Nota |
|---|:-:|:-:|---|
| tests/unit/test_metricas.py | 16 | no | nDCG, bootstrap, permutación; datos en el propio test |
| tests/temporal/test_asof_juguete.py | 7 | no | as-of sobre tablas de juguete |
| tests/unit/test_permutacion.py | 5 | no | barajado determinista |
| tests/temporal/test_muestreo_asof.py | 5 | no | muestreo con datos sintéticos |
| tests/temporal/test_items_revision_asof.py | 3 | no | regresión A1, item sintético |
| tests/unit/test_manifest.py | 3 | no | manifiesto |
| tests/unit/test_mmr.py | 3 | no | diversificación MMR |
| **Subtotal puras** | **42** | | corren en cualquier clon |
| tests/unit/test_servicio.py | 17 | sí | token, exposición, servir (gold + modelos) |
| tests/unit/test_ingesta.py | 13 | sí | contratos sobre bronze/plata |
| tests/temporal/test_oro.py | 10 | sí | capa gold |
| tests/temporal/test_asof_datos_reales.py | 8 | sí | as-of sobre datos reales |
| tests/unit/test_padron.py | 5 | sí | padrón SUNAT |
| tests/elegibilidad/test_reglas.py | 5 | sí | reglas duras sobre items |
| tests/integracion/test_paridad_servicio.py | 1 | sí | G3 (se omite sin gold/modelos) |
| tests/integracion/test_determinismo.py | 1 | sí | `lento`, reconstruye plata |
| **Subtotal con datos** | **60** | | se omiten en un clon vacío |

Para que corran todas en un clon, regenerar los datos con los `make` del pipeline (p. ej. `make plata features m2
oro`) antes de `pytest`. Las puras (42) no necesitan nada.

## 3. Reproducir el log

```
python -m pytest -rA --junitxml=docs/correccion/pytest_g5.xml
```

`-rA` lista el veredicto de cada prueba (incluidas las omitidas con su motivo); `--junitxml` deja el detalle
máquina-legible para el anexo.
