# comandos del proyecto. en windows make viene de winget (GnuWin32.Make); sin make se corre cada linea a mano.
PY = python

.PHONY: verificar ingesta plata contratos test test-determinismo todo lock

# revisa que ningun archivo de bronze haya cambiado
verificar:
	$(PY) pipelines/bronze_manifest.py verificar

# bronze -> staging. una sola fuente: make ingesta FUENTE=pac
ingesta:
	$(PY) pipelines/ingesta.py $(FUENTE)

# staging -> plata: texto reparado, dbt (modelos y pruebas), reglas as-of y contratos
plata:
	$(PY) pipelines/plata.py

# solo los contratos de pandera sobre la plata que ya existe
contratos:
	$(PY) pipelines/contratos.py

# pruebas rapidas: ingesta, manifest y pruebas temporales (unos 30 s)
test:
	$(PY) -m pytest

# reconstruye todo desde bronze en una carpeta temporal y compara con data/silver (unos 10 min)
test-determinismo:
	$(PY) -m pytest -m lento

todo: verificar ingesta plata test

# versiones exactas de las dependencias instaladas
lock:
	$(PY) pipelines/lockfile.py > requirements.lock
