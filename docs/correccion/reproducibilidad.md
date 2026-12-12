# Punto 7 del dictamen: correctitud del software y reproducibilidad

Fecha: 2026-12-05. Cubre el contrato de la matriz de evaluación, la equivalencia de orden entre evaluación y
servicio, el alcance de la sesión del servicio, el arreglo de la instalación editable, y la evidencia de
reproducibilidad (entorno, versiones, comandos, huellas, resumen de pruebas y métricas pareadas protegidas).

## 1. El contrato de la rejilla (qi, ci): el conteo no basta

`ml/evaluacion.py::matriz` reorganiza los puntajes en una matriz consulta × candidato. Antes comprobaba **solo el
conteo** (`len == nq·nc`). Como señala el dictamen, el conteo no garantiza la identidad de las celdas: una matriz
que duplica una fila y omite otra conserva el tamaño y asignaría un puntaje al candidato equivocado.

Corrección: `matriz` ahora verifica que las filas formen la **rejilla (qi, ci) completa y ordenada** (cada consulta
contra todos los candidatos, cada celda una vez, en orden), no solo el conteo. Pruebas nuevas en
`tests/unit/test_metricas.py`:

- `test_filas_duplicadas_fallan_aunque_el_conteo_cuadre` — la 2×2 que repite (0,1) y omite (1,0) ahora falla.
- `test_filas_permutadas_fallan` — dos filas intercambiadas fallan.
- `test_consulta_sin_positivos_da_ndcg_cero` — una consulta sin positivos da NDCG/recall/hitrate = 0, sin dividir
  por cero.
- (ya existían: empates deterministas por orden de candidato, y conteo incompleto.)

## 2. Evaluación y servicio dan el mismo orden (bug encontrado y corregido)

El dictamen pide comprobar que evaluación y servicio produzcan el **mismo orden**, distinguiéndolo de la igualdad
de puntajes (la API redondea a 4 decimales). Al escribir la prueba se **encontró una discrepancia real**:

- La evaluación ordena con `argsort` estable y desempata por el orden de candidato (item_key).
- El servicio ordenaba con `pandas.sort_values` (quicksort, **no estable**), así que en los empates podía devolver
  otro orden. La prueba falló en una consulta (índice 7 del top-10) antes del arreglo.

Corrección en `servicio/recomendador.py`: `sort_values(..., kind="stable")`. Como el DataFrame del proveedor viene
en orden de item_key (igual que los candidatos de la evaluación), el orden servido ahora coincide exactamente con
el evaluado. Pruebas en `tests/unit/test_servicio.py`:

- `test_servir_da_el_mismo_puntaje_que_la_evaluacion` (ya existía): el puntaje redondeado a 4 decimales coincide.
- `test_servir_da_el_mismo_ORDEN_que_la_evaluacion` (nueva): el **orden** del top-10 coincide con el de la
  evaluación para cada proveedor, pese al redondeo. Es la que detectó el bug.

## 3. Alcance de la sesión del servicio y registro de una corrida

El servicio emite un token a partir de un RUC declarado; el token asocia las solicitudes siguientes a esa sesión,
pero **no verifica la titularidad** (quién pide la sesión). Es una demostración local (ADR-008, ADR-012): el camino
completo (autenticación por token sin BOLA, recomendación, exposición, onboarding) existe, pero la verificación de
identidad real queda fuera del alcance de la tesis y debe agregarse antes de exponer.

Se registra una corrida real en `docs/correccion/registro_corrida_servicio.json`: fecha, lunes decidido, corte,
modelo servido, **huella (sha-256) del modelo**, número de candidatos y el top-5 de ítems. El RUC del proveedor se
guarda **hasheado** (`sha256('E3|' || ruc)`); los `item_key` son procedimientos de contratación pública, no datos
personales.

## 4. Instalación editable (arreglo)

`pip install -e .` fallaba: setuptools no podía autodescubrir los paquetes por los varios directorios de la raíz
(`ml/`, `pipelines/`, `servicio/`, `contracts/`, …). Los scripts de `ml/` y `pipelines/` se importan por `sys.path`
y no son paquetes instalables; el único paquete es `servicio/`. Corrección en `pyproject.toml`:

```toml
[tool.setuptools.packages.find]
include = ["servicio*"]
```

Con eso `pip install -e .` resuelve (instala las dependencias y el paquete `servicio`).

## 5. Entorno, versiones y comandos

- **Python** 3.10.11. **duckdb** 1.5.6, **lightgbm** 4.6.0, **scikit-learn** 1.7.1, **numpy** 2.2.6. Las versiones
  fijas están en `pyproject.toml` y `requirements.lock`.
- **Instalación limpia:** `python -m venv .venv`, activar, `pip install -e .`.
- **Cadena reproducible:** `make verificar` (manifest y huellas) → `make plata` → `make oro texto features` →
  `make modelos fase3b reporte`. Cada paso deja su `run_id` y sha-256.
- **Semillas:** los modelos usan `seed=0` y `deterministic=True` (LightGBM, `ml/modelos.py`); el muestreo usa
  `md5(...)` determinista; el bootstrap usa `semilla=0`.

## 6. Pruebas efectivamente ejecutadas

- Suite por defecto (`make test`, excluye la marca `lento`): **91 pruebas aprobadas, 1 deseleccionada** (la de
  determinismo, que reconstruye toda la capa plata y tarda ~10 min; se corre con `make test-determinismo`).
- Las pruebas que necesitan datos o modelos (recomendador, servicio con M4) **sí corren** en este entorno porque
  los artefactos están construidos localmente; se saltan solas (`skipif`) donde no estén.

## 7. Huellas, métricas pareadas y procedencia

- **Huellas de la corrida corregida:** `docs/correccion/huellas_corrida.json` (run_id de oro, sha-256 de los
  modelos M2 por corte y de M4, hash del código de features y de las matrices de texto, NDCG@10 de M2 en C1–C4).
- **Métricas pareadas por consulta con identificador protegido:**
  `docs/correccion/metricas_por_consulta_protegidas.csv` (26 000 consultas de C1–C4, con `id_protegido =
  sha256('E3' || ruc)[:16]`, corte, lunes, con_historial, NDCG@10 de M2 y de M1). Permite re-verificar la
  comparación sin exponer ningún RUC.

### El impedimento y la procedencia

El dictamen observa que en el clon no se resolvía el commit `fbd14b9` citado por el reporte de M2, y que faltaban
los archivos por consulta y los modelos. **La causa es de diseño, no un error:** `data/` está en `.gitignore`
porque el portal CONOSCE no declara una licencia de datos abiertos (`docs/fase0/condiciones_uso.md`, ADR-001). Solo
se versionan el **código, los contratos y los manifests**; los datos, las features, los modelos y los resultados
por consulta **se regeneran** con la cadena de `make`. No se perdió ningún archivo: no se versionan a propósito.

Procedencia de la corrida corregida (la de este dictamen): se construyó sobre el árbol de trabajo encima del commit
`7aa8768`, con los cambios de los puntos 1–7 (entrenamiento as-of el corte, `pipelines/asof_muestreo.sql`, el fix de
orden del servicio, el guard de `matriz`). Al commitear esos cambios, ese commit será el que vincule el informe
corregido con sus resultados; las huellas de `huellas_corrida.json` fijan los artefactos exactos.

## Reproducir

Contrato de la matriz: `tests/unit/test_metricas.py`. Orden eval/servicio: `tests/unit/test_servicio.py`.
Instalación: `pyproject.toml`. Huellas, métricas protegidas y registro de corrida: los tres archivos de
`docs/correccion/` nombrados arriba.
