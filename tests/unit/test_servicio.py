# pruebas del servicio de la fase 4 (ADR-012). la autenticacion, la exposicion y el onboarding no necesitan datos:
# usan una base duckdb temporal. las que necesitan el modelo y las features se saltan si no estan construidas.

import datetime as dt
import os, sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from servicio import auth, exposicion, onboarding  # noqa: E402
from servicio.almacen import Almacen  # noqa: E402


@pytest.fixture
def alm(tmp_path):
    a = Almacen(str(tmp_path / "s.duckdb"))
    yield a
    a.cerrar()


# ---- autenticacion (ADR-008)

def test_token_devuelve_su_actor(alm):
    t = auth.emitir(alm.con, "20100000001")
    assert auth.actor_del_token(alm.con, t) == "20100000001"


def test_token_invalido_no_da_actor(alm):
    auth.emitir(alm.con, "20100000001")
    assert auth.actor_del_token(alm.con, "no-es-un-token") is None


def test_un_token_solo_sirve_para_su_actor(alm):
    # no hay forma de pedir las recomendaciones de otro RUC: el actor sale del token (sin BOLA)
    ta = auth.emitir(alm.con, "AAA")
    tb = auth.emitir(alm.con, "BBB")
    assert auth.actor_del_token(alm.con, ta) == "AAA"
    assert auth.actor_del_token(alm.con, tb) == "BBB"


def test_token_vencido_no_sirve(alm):
    ayer = dt.datetime.now() - dt.timedelta(days=1)
    t = auth.emitir(alm.con, "AAA", horas=1, ahora=ayer)
    assert auth.actor_del_token(alm.con, t) is None


def test_token_revocado_no_sirve(alm):
    t = auth.emitir(alm.con, "AAA")
    auth.revocar(alm.con, t)
    assert auth.actor_del_token(alm.con, t) is None


def test_el_token_no_se_guarda_en_claro(alm):
    t = auth.emitir(alm.con, "AAA")
    guardado = alm.con.execute("select token_sha256 from sesiones").fetchone()[0]
    assert t not in guardado and len(guardado) == 64


# ---- exposicion (H-10)

def _salida(actor="AAA", n=3):
    return {"actor_id": actor, "lunes": "2025-06-02", "corte": "C1", "con_candidatos": True,
            "recomendaciones": [{"posicion": i + 1, "item_key": f"it{i}", "puntaje": 1.0 - i / 10}
                                for i in range(n)]}


def _version():
    return {"modelo": "M2", "regla": "v1", "shas": {"C1": "abc"}}


def test_exposicion_guarda_una_fila_por_item(alm):
    exposicion.registrar(alm.con, _salida(n=3), _version())
    assert alm.con.execute("select count(*) from exposicion").fetchone()[0] == 3


def test_exposicion_vacia_no_escribe(alm):
    exposicion.registrar(alm.con, {"actor_id": "AAA", "lunes": "2025-06-02", "corte": "C1",
                                   "con_candidatos": False, "recomendaciones": []}, _version())
    assert alm.con.execute("select count(*) from exposicion").fetchone()[0] == 0


def test_exposicion_de_actor_solo_trae_lo_suyo(alm):
    exposicion.registrar(alm.con, _salida("AAA", 2), _version())
    exposicion.registrar(alm.con, _salida("BBB", 3), _version())
    assert len(exposicion.de_actor(alm.con, "AAA")) == 2


# ---- onboarding (arranque en frio)

def test_onboarding_normaliza_la_region(alm):
    r = onboarding.declarar(alm.con, "AAA", " arequipa ")
    assert r["region"] == "AREQUIPA"


def test_onboarding_rechaza_region_desconocida(alm):
    with pytest.raises(ValueError):
        onboarding.declarar(alm.con, "AAA", "Narnia")


def test_onboarding_reemplaza_la_declaracion_previa(alm):
    onboarding.declarar(alm.con, "AAA", "LIMA")
    onboarding.declarar(alm.con, "AAA", "CUSCO")
    assert onboarding.de_actor(alm.con, "AAA")["region"] == "CUSCO"


# ---- recomendador (necesita modelo y features; se salta si no estan)

def _hay_datos():
    from servicio.recomendador import Recomendador
    r = Recomendador()
    return os.path.isdir(r.dir_features) and r.lunes_disponibles() and \
        os.path.exists(os.path.join(r.dir_m2, "modelo_C1.txt"))


@pytest.mark.skipif(not _hay_datos(), reason="faltan el modelo M2 o las features de evaluacion")
def test_recomendar_ordena_y_respeta_n():
    import pyarrow.parquet as pq
    from servicio.recomendador import Recomendador
    r = Recomendador()
    lunes = r.lunes_disponibles()[-1]
    actor = pq.read_table(os.path.join(r.dir_features, f"lunes={lunes}.parquet"),
                          columns=["actor_id"]).column("actor_id")[0].as_py()
    out = r.recomendar(actor, lunes, n=5)
    assert out["con_candidatos"] and len(out["recomendaciones"]) <= 5
    puntajes = [x["puntaje"] for x in out["recomendaciones"]]
    assert puntajes == sorted(puntajes, reverse=True)


def _hay_m4():
    from servicio.recomendador import Recomendador
    r = Recomendador()
    return _hay_datos() and os.path.exists(os.path.join(r.dir_m4, "modelo_m4_V.txt"))


@pytest.mark.skipif(not _hay_m4(), reason="falta M4 (make frio)")
def test_el_enrutador_manda_las_consultas_frias_a_m4():
    # ADR-014: M4 esta adoptado, asi que servir tiene que usar el mismo enrutador que se evaluo
    import frio as fri
    from servicio.recomendador import Recomendador
    r = Recomendador()
    lunes = r.lunes_disponibles()[0]
    df = r._features_lunes(lunes)
    frios = df.loc[fri.sin_historial(df), "actor_id"].unique()
    tibios = df.loc[~fri.sin_historial(df), "actor_id"].unique()
    if not len(frios) or not len(tibios):
        pytest.skip("ese lunes no tiene los dos tipos de proveedor")
    assert r.recomendar(frios[0], lunes, n=5)["modelo"] == "M4"
    assert r.recomendar(tibios[0], lunes, n=5)["modelo"] == "M2"
    assert r.version()["modelo"] == "M2+M4"


@pytest.mark.skipif(not _hay_m4(), reason="falta M4 (make frio)")
def test_servir_da_el_mismo_puntaje_que_la_evaluacion():
    # la invariante del modulo: servir reproduce lo que se evaluo, sin recalcular nada distinto
    import datetime as dt

    import lightgbm as lgb
    import frio as fri
    import protocolo
    from servicio.recomendador import Recomendador
    r = Recomendador()
    lunes = r.lunes_disponibles()[0]
    corte = protocolo.corte_de(dt.date.fromisoformat(lunes))
    df = r._features_lunes(lunes)
    frios = df.loc[fri.sin_historial(df), "actor_id"].unique()
    if not len(frios):
        pytest.skip("ese lunes no tiene proveedores sin historial")
    m2 = lgb.Booster(model_file=os.path.join(r.dir_m2, f"modelo_{corte}.txt"))
    m4 = lgb.Booster(model_file=os.path.join(r.dir_m4, f"modelo_m4_{corte}.txt"))
    esperado = fri.puntaje(m4, m2, df, r.frio())
    actor = frios[0]
    de_eval = dict(zip(df.loc[df["actor_id"] == actor, "item_key"],
                       esperado[(df["actor_id"] == actor).to_numpy()]))
    for x in r.recomendar(actor, lunes, n=10)["recomendaciones"]:
        assert round(de_eval[x["item_key"]], 4) == x["puntaje"]


@pytest.mark.skipif(not _hay_m4(), reason="falta M4 (make frio)")
def test_la_region_declarada_no_puede_mirar_el_futuro():
    # una region declarada en t o despues no entra en la recomendacion de t (filtro valid_from < t del ADR-002).
    # por eso el onboarding solo sirve para lunes posteriores a la declaracion
    import datetime as dt

    import frio as fri
    from servicio.recomendador import Recomendador
    r = Recomendador()
    lunes = r.lunes_disponibles()[0]
    t = dt.date.fromisoformat(lunes)
    df = r._features_lunes(lunes)
    frios = df.loc[fri.sin_historial(df), "actor_id"].unique()
    if not len(frios):
        pytest.skip("ese lunes no tiene proveedores sin historial")
    actor, f = frios[0], r.frio()
    antes = f.agregar(df[df["actor_id"] == actor], t)["f_depto_declarado"].to_numpy()
    f.region_declarada(actor, "AREQUIPA", t)                      # declarada el mismo dia: no cuenta
    import numpy as np
    np.testing.assert_array_equal(antes, f.agregar(df[df["actor_id"] == actor], t)["f_depto_declarado"].to_numpy())
    f.region_declarada(actor, "AREQUIPA", t - dt.timedelta(days=1))  # declarada el dia antes: si cuenta
    despues = f.agregar(df[df["actor_id"] == actor], t)["f_depto_declarado"].to_numpy()
    assert not np.array_equal(antes, despues) or np.all(np.isnan(antes))


@pytest.mark.skipif(not _hay_m4(), reason="falta M4 (make frio)")
def test_servir_da_el_mismo_ORDEN_que_la_evaluacion():
    # distinto de igualdad de puntajes: aunque la API redondea el puntaje a 4 decimales, el ORDEN servido debe ser
    # el mismo que el de la evaluacion, que ordena por el puntaje sin redondear y desempata por orden de candidato
    # (dictamen E3 punto 7). Si el redondeo o un empate reordenaran, este test lo detecta.
    import datetime as dt

    import lightgbm as lgb
    import numpy as np
    import frio as fri
    import protocolo
    from servicio.recomendador import Recomendador
    r = Recomendador()
    lunes = r.lunes_disponibles()[0]
    corte = protocolo.corte_de(dt.date.fromisoformat(lunes))
    df = r._features_lunes(lunes)
    actores = df["actor_id"].unique()
    m2 = lgb.Booster(model_file=os.path.join(r.dir_m2, f"modelo_{corte}.txt"))
    m4 = lgb.Booster(model_file=os.path.join(r.dir_m4, f"modelo_m4_{corte}.txt"))
    esperado = fri.puntaje(m4, m2, df, r.frio())
    revisados = 0
    for actor in actores[:50]:
        m = (df["actor_id"] == actor).to_numpy()
        items = df.loc[m, "item_key"].to_numpy()
        s = esperado[m]
        # orden de evaluacion: estable, desempata por el orden de candidato (item_key del archivo de features)
        orden_eval = items[np.argsort(-s, kind="stable")][:10].tolist()
        orden_servido = [x["item_key"] for x in r.recomendar(actor, lunes, n=10)["recomendaciones"]]
        assert orden_servido == orden_eval, f"orden distinto para {actor}"
        revisados += 1
    assert revisados > 0
