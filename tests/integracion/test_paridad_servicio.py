# Paridad servicio <-> evaluacion (dictamen G3).
#
# El recomendador que sirve (servicio/recomendador.py) debe ordenar los candidatos de un proveedor EXACTAMENTE igual
# que la evaluacion offline: mismo modelo del corte, mismas features del lunes y el mismo desempate estable por
# item_key (ADR-010, dictamen E3 punto 7). Esta prueba lo comprueba sobre un caso real: para un proveedor CON
# historial (ruta M2, sin el enrutador de frio) compara el top-10 servido contra el top-10 recomputado por la
# evaluacion. El orden debe coincidir y los puntajes diferir en menos de la tolerancia.
#
# Se omite si faltan la capa gold de features, el modelo M2 o consultas.parquet (igual que el resto de pruebas que
# dependen de datos regenerables).

import os
import sys

import duckdb
import pandas as pd
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for sub in ("pipelines", "ml", "servicio"):
    sys.path.insert(0, os.path.join(RAIZ, sub))

FEATURES_DIR = os.path.join(RAIZ, "data", "gold", "features", "evaluacion")
M2_DIR = os.path.join(RAIZ, "data", "experimentos", "m2")
CONSULTAS = os.path.join(RAIZ, "data", "gold", "consultas.parquet")
# el servicio redondea el puntaje que muestra a 4 decimales (recomendador.py, campo "puntaje" de la respuesta);
# la paridad se comprueba a esa precision de salida: el orden debe ser identico y el puntaje debe coincidir una vez
# redondeado el valor de la evaluacion a 4 decimales. A precision completa la diferencia es 0 (ambos usan el mismo
# modelo, las mismas features y el mismo puntaje_m2).
DECIMALES_SERVICIO = 4


def _caso_con_historial():
    import protocolo
    con = duckdb.connect()
    gold = CONSULTAS.replace("\\", "/")
    for f in sorted(os.listdir(FEATURES_DIR)):
        if not f.startswith("lunes="):
            continue
        t = f.removeprefix("lunes=").removesuffix(".parquet")
        corte = protocolo.corte_de(pd.Timestamp(t).date())
        if corte not in protocolo.PRUEBA:
            continue
        fila = con.execute(f"""select actor_id from read_parquet('{gold}')
            where rol='evaluacion' and corte='{corte}' and lunes=date '{t}' and con_historial
            order by actor_id limit 1""").fetchall()
        if fila:
            return fila[0][0], t, corte
    return None


def test_servicio_reproduce_el_orden_y_los_puntajes_de_la_evaluacion():
    if not (os.path.isdir(FEATURES_DIR) and os.path.exists(os.path.join(M2_DIR, "modelo_C1.txt"))
            and os.path.exists(CONSULTAS)):
        pytest.skip("faltan gold/features, el modelo M2 o consultas.parquet (correr make features m2 oro)")
    caso = _caso_con_historial()
    if caso is None:
        pytest.skip("no hay un proveedor con historial en un lunes evaluable")
    actor, lunes, corte = caso

    import experimento as ex
    from modelos import puntaje_m2
    from features import FEATURES
    from recomendador import Recomendador

    reco = Recomendador(RAIZ)
    servido = reco.recomendar(actor, lunes, n=10)
    assert servido["modelo"] == "M2", "el caso debe ir por la ruta M2 (proveedor con historial)"
    serv = [(x["item_key"], x["puntaje"]) for x in servido["recomendaciones"]]

    df = ex.leer_lunes(pd.Timestamp(lunes).date())
    d = df[df["actor_id"] == actor].copy()
    modelo, _ = reco.modelo(corte)
    d["p"] = puntaje_m2(modelo, d, FEATURES)
    d = d.sort_values("p", ascending=False, kind="stable").head(10)
    evaln = list(zip(d["item_key"].tolist(), d["p"].tolist()))

    assert [i for i, _ in serv] == [i for i, _ in evaln], "el orden servido difiere del de la evaluacion"
    for (_, ps), (_, pe) in zip(serv, evaln):
        assert ps == round(pe, DECIMALES_SERVICIO), f"puntaje servido {ps} vs evaluacion {pe} (a {DECIMALES_SERVICIO} decimales)"
