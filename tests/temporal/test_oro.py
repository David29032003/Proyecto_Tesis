# pruebas temporales de la capa oro y de las features (ADR-004, ADR-010, H-03, H-04, H-12)
# necesitan haber corrido make plata, make oro y make features.
import datetime as dt, os, sys

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import protocolo  # noqa: E402

GOLD = os.path.join(RAIZ, "data", "gold").replace("\\", "/")
SILVER = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
FEATS = os.path.join(GOLD, "features").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.exists(f"{GOLD}/consultas.parquet"), reason="falta la capa oro (make oro)")
LUNES_PRUEBA = dt.date(2025, 6, 2)


def plata(filtro_futuro=None):
    # plata con las macros de asof.sql; filtro_futuro = t borra todo lo que se conoce despues de t
    c = duckdb.connect()
    c.execute("set enable_progress_bar=false")
    for t in ["items", "ofertas", "adjudicaciones", "actores", "remype", "sanciones", "sanciones_cobertura",
              "consorcio_integrantes", "pac_lineas"]:
        donde = ""
        if filtro_futuro and t in ("ofertas", "adjudicaciones"):
            donde = f"where conocida_desde <= date '{filtro_futuro}'"
        c.execute(f"create table {t} as select * from read_parquet('{SILVER}/{t}.parquet') {donde}")
    c.execute(open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8").read())
    return c


def test_cortes_y_embargo():
    lunes = pq.read_table(f"{GOLD}/consultas.parquet", columns=["rol", "lunes", "corte"]).to_pandas()
    ev = lunes[lunes["rol"] == "evaluacion"]
    assert ev["lunes"].max() <= protocolo.ULTIMO_LUNES_EVALUADO < dt.date(2026, 6, 1)
    for corte, d in ev.groupby("corte"):
        assert sorted(d["lunes"].unique()) == protocolo.lunes_de_corte(corte)
    # ningun lunes de entrenamiento de un corte cae dentro del embargo de 6 semanas antes del corte
    for corte, c in protocolo.CORTES.items():
        assert max(protocolo.lunes_de_entrenamiento(corte)) <= c - dt.timedelta(weeks=6)


def test_candidatos_son_items_abiertos_de_cada_lunes():
    c = plata()
    rng = np.random.default_rng(0)
    todos = [r[0] for r in c.execute(f"select distinct lunes from read_parquet('{GOLD}/candidatos.parquet')").fetchall()]
    for t in rng.choice(todos, 25, replace=False):
        a = c.execute(f"select count(*) from read_parquet('{GOLD}/candidatos.parquet') where lunes = $t", {"t": t}).fetchone()[0]
        dif = c.execute(f"""select count(*) from (select item_key from items_abiertos($t)
                            except select item_key from read_parquet('{GOLD}/candidatos.parquet') where lunes = $t)""",
                        {"t": t}).fetchone()[0]
        assert dif == 0 and a == c.execute("select count(*) from items_abiertos($t)", {"t": t}).fetchone()[0]


def test_la_muestra_no_depende_de_los_modelos():
    # muestra = los 500 proveedores activos y elegibles con menor md5(actor_id || '|' || lunes)
    c = plata()
    t = LUNES_PRUEBA
    esperado = [r[0] for r in c.execute("""
        select actor_id from (select distinct o.postor_actor_id as actor_id
            from items_abiertos($t) a join ofertas o using (item_key)
            join actores ac on ac.actor_id = o.postor_actor_id and ac.ruc_valido
            where o.tipo_postor = 'proveedor'
              and o.postor_actor_id not in (select actor_id from sancionados_asof($t)))
        order by md5(actor_id || '|' || $t) limit 500""", {"t": t}).fetchall()]
    gold = [r[0] for r in c.execute(f"""select actor_id from read_parquet('{GOLD}/consultas.parquet')
                                        where lunes = $t and rol = 'evaluacion' order by orden_muestra""",
                                    {"t": t}).fetchall()]
    assert gold == esperado


def test_perfil_no_cambia_si_se_borra_el_futuro():
    import oro
    t = LUNES_PRUEBA
    c = plata(filtro_futuro=t)
    c.execute(f"""create temp table s as select distinct actor_id from read_parquet('{GOLD}/consultas.parquet')
                  where lunes = date '{t}'""")
    nuevo = oro.perfil(c, t).to_pandas().sort_values("actor_id").reset_index(drop=True)
    gold = pd.read_parquet(f"{GOLD}/perfiles.parquet", filters=[("lunes", "==", t)]).sort_values("actor_id").reset_index(drop=True)
    pd.testing.assert_frame_equal(nuevo, gold, check_dtype=False)


def test_interacciones_v2_se_conocen_despues_de_la_oferta_y_de_la_membresia():
    c = duckdb.connect()
    malos = c.execute(f"""
        select count(*) from read_parquet('{GOLD}/interacciones.parquet') v2
        join read_parquet('{SILVER}/ofertas.parquet') o
          on v2.nivel = 'postulo_en_consorcio' and o.item_key = v2.item_key and o.postor_actor_id = v2.consorcio_actor_id
        where v2.conocida_desde < o.conocida_desde""").fetchone()[0]
    assert malos == 0


@pytest.mark.skipif(not os.path.isdir(f"{FEATS}/evaluacion"), reason="faltan las features (make features)")
def test_features_no_cambian_si_se_borra_el_futuro():
    # H-03: todas las features de un lunes se pueden calcular solo con lo conocido ese lunes. se recalculan
    # despues de borrar las interacciones que se conocen despues de t y tienen que salir identicas.
    import features as ft
    t = LUNES_PRUEBA
    ctx = ft.Contexto()
    ctx.con.execute(f"delete from interacciones where conocida_desde > date '{t}'")
    nuevo = ctx.lunes(t, "evaluacion").to_pandas()
    guardado = pd.read_parquet(f"{FEATS}/evaluacion/lunes={t}.parquet")
    for col in ft.FEATURES:
        np.testing.assert_allclose(nuevo[col].to_numpy(np.float64), guardado[col].to_numpy(np.float64),
                                   rtol=1e-6, atol=1e-6, err_msg=col, equal_nan=True)
    # y sin el futuro no queda ninguna etiqueta: todas las ofertas a items abiertos en t se conocen despues de t
    assert nuevo["label"].sum() == 0 and guardado["label"].sum() > 0


@pytest.mark.skipif(not os.path.isdir(f"{FEATS}/entrenamiento"), reason="faltan las features (make features)")
def test_entrenamiento_de_un_corte_solo_usa_lo_conocido_en_el_corte():
    import modelos as mo
    import features as ft
    for corte in ["V", "C3"]:
        c = pd.Timestamp(protocolo.CORTES[corte])
        entren, valid = mo.datos_entrenamiento(corte, ft.carpeta_features(), ["p_log_ofertas"])
        d = pd.concat([entren, valid])
        assert (d["abierto_hasta"] + pd.Timedelta(days=1) <= c).all()
        assert (d.loc[d["y"] == 1, "oferta_conocida_desde"] <= c).all()
        assert d["lunes"].max() <= c - pd.Timedelta(weeks=6)
        assert (d.groupby("grupo_q")["y"].max() == 1).all()


def test_roles_del_adr_011():
    q = pq.read_table(f"{GOLD}/consultas.parquet", columns=["rol", "lunes", "corte"]).to_pandas()
    # el corte de confirmacion esta entero despues del embargo que fijo el ADR-010
    conf = q[q["rol"] == "confirmacion"]
    assert conf["lunes"].min() > protocolo.ULTIMO_LUNES_EVALUADO
    assert sorted(conf["lunes"].unique()) == protocolo.lunes_confirmacion()
    # el piloto diario son 3 fechas por semana del corte C1, una de ellas el lunes
    diario = sorted(q.loc[q["rol"] == "diario", "lunes"].unique())
    assert diario == protocolo.fechas_piloto()
    assert sum(t.weekday() == 0 for t in diario) == protocolo.SEMANAS_CORTE
    assert set(q.loc[q["rol"] == "diario", "corte"]) == {protocolo.CORTE_PILOTO}
    # agregarlos no movio ninguna consulta de los cortes de las fases 2 y 3
    ev = q[q["rol"] == "evaluacion"]
    assert len(ev) == len(protocolo.lunes_evaluados()) * protocolo.CONSULTAS_EVALUACION


def test_m4_solo_usa_lo_que_existe_sin_historial():
    # ADR-011: nada de historial del proveedor ni m0_pop, que se segmenta con el historial
    import frio as fri
    prohibidas = [c for c in fri.COLUMNAS if c.startswith("x_") or c == "m0_pop"
                  or (c.startswith("p_") and not c.startswith("p_mype") and c != "p_no_mype_ventas")]
    assert prohibidas == []


@pytest.mark.skipif(not os.path.isdir(f"{FEATS}/evaluacion"), reason="faltan las features (make features)")
def test_features_frias_no_cambian_si_se_borra_el_futuro():
    # f_depto_declarado sale de la region declarada mas reciente anterior a t: borrar lo posterior no la mueve
    import frio as fri
    t = LUNES_PRUEBA
    df = pd.read_parquet(f"{FEATS}/evaluacion/lunes={t}.parquet", columns=["actor_id", "item_key", "lunes"])
    fr = fri.Frio()
    antes = fr.agregar(df, t)
    fr.con.execute(f"delete from rm where valid_from >= date '{t}'")
    for col in fri.NUEVAS:
        np.testing.assert_array_equal(antes[col].to_numpy(), fr.agregar(df, t)[col].to_numpy())
