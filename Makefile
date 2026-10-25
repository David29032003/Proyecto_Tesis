# comandos del proyecto. en windows make viene de winget (GnuWin32.Make); sin make se corre cada linea a mano.
PY = python

.PHONY: verificar ingesta

# revisa que ningun archivo de bronze haya cambiado
verificar:
	$(PY) pipelines/bronze_manifest.py verificar

# bronze -> staging. una fuente: make ingesta FUENTE=pac
ingesta:
	$(PY) pipelines/ingesta.py $(FUENTE)
