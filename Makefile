# comandos del proyecto. en windows make viene de winget (GnuWin32.Make); sin make se corre cada linea a mano.
PY = python

.PHONY: verificar ingesta plata contratos test test-determinismo todo lock oro texto features baselines m2 ablacion m3 sensibilidad modelos reporte evaluacion permutacion diario frio frio-posterior fase3b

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

# ---- fases 2 y 3 (docs/adr/ADR-010-protocolo-evaluacion.md)

# plata -> oro: candidatos, interacciones, items versionados, consultas, elegibilidad y perfiles (~3 min)
oro:
	$(PY) pipelines/oro.py

# tf-idf, grupos de rubro y svd, ajustados con items anteriores al primer corte (~1 min)
texto:
	$(PY) ml/texto.py

# features proveedor x item de cada lunes con consultas (~15 min la primera vez)
features:
	$(PY) ml/features.py

# referencias, M0 y M1 (fase 2)
baselines:
	$(PY) ml/experimento.py baselines

# LightGBM LambdaRank y criterio de la fase 3
m2:
	$(PY) ml/experimento.py m2

# M2 sin cada familia de features
ablacion:
	$(PY) ml/experimento.py ablacion

# dos torres y criterio del ADR-007
m3:
	$(PY) ml/experimento.py m3

# M2 con la regla de consorcios v2 (ADR-005)
sensibilidad:
	$(PY) ml/features.py --regla v2
	$(PY) ml/experimento.py sensibilidad

modelos: baselines m2 ablacion m3

# ---- fase 3b (docs/adr/ADR-011-fuga-frecuencia-y-arranque-en-frio.md)

# prueba de fuga sobre M2: etiquetas barajadas, una feature sola y familias permutadas
permutacion:
	$(PY) ml/experimento.py permutacion

# piloto de decision diaria en el corte C1, con M1 y M2 ya congelados
diario:
	$(PY) ml/experimento.py diario

# M4 y enrutador para proveedores sin historial, con el corte de confirmacion C5
frio:
	$(PY) ml/experimento.py frio

# M4 partido segun el proveedor tenga acreditacion remype (analisis posterior, no estaba en el ADR-011)
frio-posterior:
	$(PY) ml/experimento.py frio_posterior

fase3b: permutacion diario frio frio-posterior

# tablas de resultados para docs/fase2, docs/fase3 y docs/fase3b
reporte:
	$(PY) ml/reporte.py

evaluacion: oro texto features modelos fase3b reporte

# versiones exactas de las dependencias instaladas
lock:
	$(PY) pipelines/lockfile.py > requirements.lock
