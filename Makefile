# comandos del proyecto. en windows make viene de winget (GnuWin32.Make); sin make se corre cada linea a mano.
PY = python

.PHONY: verificar ingesta plata contratos test test-determinismo todo lock oro texto features baselines m2 ablacion m3 sensibilidad modelos reporte evaluacion permutacion diario frio frio-posterior fase3b api tablero sbom cobertura-frio padron embeddings m5 m6 m7 m2-igual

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

# ---- ADR-015: M5, embeddings densos de texto

# embeddings de los items con un modelo pre-entrenado y congelado, desde la cache local (~2 h en CPU)
embeddings:
	$(PY) ml/embeddings.py

# M5a (M2 + x_emb_cos) y M5b (x_texto_cos reemplazada), con los hiperparametros de M2
m5:
	$(PY) ml/experimento.py m5

# ---- ADR-016: M6, BM25 como representacion lexica (necesita items_bm25.npz de make texto)
# M6a (M2 + x_bm25) y M6b (x_texto_cos reemplazada por x_bm25), con los hiperparametros de M2
m6:
	$(PY) ml/experimento.py m6

# ---- ADR-017: M7, reordenamiento por diversidad con MMR sobre el orden de M2 (sin entrenar)
m7:
	$(PY) ml/experimento.py m7

# invariante del ADR-015: agregar x_emb_cos a los parquet no puede mover M2, que se entrena con las 44
# columnas de siempre. Guardar el resumen antes, correr make features y m2, y comparar:
#   make m2-igual ANTES=ruta/al/resumen_previo.json
m2-igual:
	$(PY) pipelines/comparar_resumen.py $(ANTES) data/experimentos/m2/resumen.json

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

# ---- fase 4 (docs/adr/ADR-012-servicio-local-y-seguridad.md)

# API local del recomendador: solo 127.0.0.1, no se expone (ADR-008)
api:
	$(PY) -m uvicorn servicio.api:app --host 127.0.0.1 --port 8000

# tablero del piloto sobre la API (en otra terminal)
tablero:
	$(PY) -m streamlit run servicio/tablero.py

# SBOM del proyecto desde requirements.lock (H-13)
sbom:
	$(PY) pipelines/sbom.py

# padron reducido del RUC (SUNAT) -> departamento por RUC, mas la validacion del supuesto temporal (ADR-014).
# el zip se descarga a data/bronze/sunat/snapshot=<fecha>/ y se registra con make verificar
padron:
	$(PY) pipelines/padron_sunat.py

# cobertura del dato de region (remype + onboarding) para los proveedores sin historial
cobertura-frio:
	$(PY) pipelines/cobertura_frio.py --rol evaluacion
	$(PY) pipelines/cobertura_frio.py --rol entrenamiento

# versiones exactas de las dependencias instaladas
lock:
	$(PY) pipelines/lockfile.py > requirements.lock
