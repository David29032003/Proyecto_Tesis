# reprocesar desde bronze da la misma plata (gate de la fase 1, H-06).
# rehace todo en una carpeta temporal: ingesta (lee bronze, que es solo lectura), texto, dbt y contratos.
# despues compara la huella de contenido de cada tabla con la plata de data/silver.
# tarda unos 10 minutos: python -m pytest -m lento   (o make test-determinismo)
import glob, json, os, shutil

import duckdb
import pytest

import ingesta
import plata

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SILVER = os.path.join(RAIZ, "data", "silver")


@pytest.mark.lento
def test_reconstruir_desde_bronze_da_la_misma_plata(tmp_path, monkeypatch):
    actuales = sorted(glob.glob(os.path.join(SILVER, "*.parquet")))
    if not actuales:
        pytest.skip("falta la capa plata (correr make plata)")
    shutil.copytree(os.path.join(RAIZ, "data", "manifests"), tmp_path / "data" / "manifests")
    monkeypatch.setattr(ingesta, "STAGING", str(tmp_path / "data" / "staging"))
    ingesta.main([])
    corrida = plata.construir(datos=str(tmp_path))

    con = duckdb.connect()
    distintas = []
    for ruta in actuales:
        nombre = os.path.basename(ruta)
        esperado = plata.huella_contenido(con, ruta.replace("\\", "/"))
        if corrida["plata"][nombre]["contenido"] != esperado:
            distintas.append(nombre)
    # se guarda el resultado para la documentacion de la fase 1
    resumen = {"tablas": len(actuales), "distintas": distintas,
               "bytes_iguales": [os.path.basename(r) for r in actuales
                                 if corrida["plata"][os.path.basename(r)]["sha256"] == plata.sha256(r)],
               "run_id_reconstruccion": corrida["run_id"]}
    os.makedirs(os.path.join(SILVER, "_corridas"), exist_ok=True)
    with open(os.path.join(SILVER, "_corridas", "determinismo.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)
    assert distintas == [], f"tablas con contenido distinto al reconstruir: {distintas}"
