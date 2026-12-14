# comandos del proyecto. en windows make viene de winget (GnuWin32.Make); sin make se corre cada linea a mano.
PY = python

.PHONY: verificar ingesta plata contratos test test-determinismo todo lock oro texto features baselines m2 ablacion m3 sensibilidad modelos reporte evaluacion permutacion diario frio frio-posterior fase3b api tablero sbom cobertura-frio padron embeddings m5 m6 m7 m2-igual reproducir-cuadro7 manifiesto incidencia-items sensibilidad-items intervalo-publicacion medicion-fuga adopcion-segmentos interacciones-e4 barajado-f1 analisis-errores-f3 proxy-monto frio-pareado-d2 padron-estabilidad sensibilidad-ic-f5 paridad-servicio reseudonimizar-g4 equivalencia-f2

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

# ---- dictamen H1/B1: reconstruye el Cuadro 7 (medias, diferencias, umbral de H1) desde el CSV por consulta,
# sin necesidad de datos ni modelos. Escribe docs/correccion/cuadro7_reconstruido.md
reproducir-cuadro7:
	$(PY) ml/reproducir_cuadro7.py

# ---- dictamen H1: manifiesto unico de la corrida con SHA-256 completos de bronze y de cada artefacto en disco
# (silver, gold, caracteristicas, modelos, predicciones). Escribe docs/correccion/manifest.json
manifiesto:
	$(PY) pipelines/manifiesto.py

# ---- dictamen A1: incidencia del sesgo por revision de items (items multi-version y candidatos afectados por
# corte). Escribe docs/correccion/incidencia_items.md
incidencia-items:
	$(PY) pipelines/incidencia_items.py

# ---- dictamen A1 (paso 3): sensibilidad de M1 y M2 a la politica conservadora (excluir los items afectados),
# reevaluando con los modelos ya entrenados. Escribe docs/correccion/sensibilidad_items.md
sensibilidad-items:
	$(PY) ml/sensibilidad_items.py

# ---- dictamen A2: intervalo entre el cierre del item y la buena pro (disponibilidad de las senales de terceros)
intervalo-publicacion:
	$(PY) pipelines/intervalo_publicacion.py

# ---- dictamen A3: medicion de la fuga por seleccion de la muestra de entrenamiento (altas/bajas por corte) con
# claves seudonimizadas por HMAC. Escribe docs/correccion/fuga_diff_actores.csv
medicion-fuga:
	$(PY) pipelines/medicion_fuga.py

# ---- dictamen B3: segunda condicion de adopcion de M2 (ningun segmento cae >5 %). Cuadro de segmentos con IC
# pareado por proveedor. Escribe docs/correccion/adopcion_segmentos.md y metricas_por_consulta_segmentos.csv
adopcion-segmentos:
	$(PY) ml/segmentos_adopcion.py

# ---- dictamen E4: aporte de las interacciones (M2 vs modelo aditivo num_leaves=2, mismas 44 caracteristicas).
# Entrena el aditivo. Escribe docs/correccion/interacciones_e4.md
interacciones-e4:
	$(PY) ml/interacciones_e4.py

# ---- dictamen F1: barajado de etiquetas sin las familias de popularidad e item (34 caracteristicas). Entrena.
# Escribe docs/correccion/barajado_sin_popularidad.md
barajado-f1:
	$(PY) ml/barajado_sin_popularidad_f1.py

# ---- dictamen F3: analisis de errores reproducible (Cuadro 15, 12 casos trazables con SHAP + histograma de Delta).
# Escribe docs/correccion/analisis_errores_f3.md y casos_trazables_f3.csv
analisis-errores-f3:
	$(PY) ml/analisis_errores_f3.py

# ---- dictamen C3: proxy "no MYPE por ventas" por monto adjudicado y categoria region desconocida.
# Escribe docs/correccion/proxy_monto_c3.md
proxy-monto:
	$(PY) pipelines/proxy_monto.py

# ---- dictamen D2: C5 frio pareado por procedencia de la region (M4 - M2 con IC). Escribe
# docs/correccion/frio_pareado_c5.csv y frio_pareado_d2.md
frio-pareado-d2:
	$(PY) ml/frio_pareado_d2.py

# ---- dictamen D4: estabilidad del departamento del padron SUNAT entre dos capturas (cota del supuesto de
# domicilio estable). Requiere una captura nueva del padron (ruta con fecha AAAA-MM-DD). Escribe
# docs/correccion/padron_estabilidad_d4.md
padron-estabilidad:
	$(PY) pipelines/padron_estabilidad.py --nuevo data/padron_d4/padron_2026-12-13.zip

# ---- dictamen F5: sensibilidad del IC al agrupamiento del bootstrap (proveedor / lunes / proveedor x lunes).
# Escribe docs/correccion/sensibilidad_ic_f5.md
sensibilidad-ic-f5:
	$(PY) ml/sensibilidad_ic_f5.py

# ---- dictamen G3: caso minimo de paridad servicio <-> evaluacion (seudonimizado + huellas).
# Escribe docs/correccion/paridad_servicio_g3.md. Prueba automatica: tests/integracion/test_paridad_servicio.py
paridad-servicio:
	$(PY) servicio/paridad.py

# ---- dictamen G4: reseudonimiza la evidencia por consulta con HMAC-SHA-256 (clave secreta local), en vez del
# hash sin clave reversible. Regenera docs/correccion/metricas_por_consulta_protegidas.csv sin cambiar el Cuadro 7
reseudonimizar-g4:
	$(PY) pipelines/reseudonimizar_g4.py

# ---- dictamen F2: prueba de equivalencia (TOST, margen +/-0.02) del piloto diario lunes vs otras fechas.
# Escribe docs/correccion/equivalencia_diaria_f2.md
equivalencia-f2:
	$(PY) ml/equivalencia_f2.py
