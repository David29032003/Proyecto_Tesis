# pruebas temporales con datos de juguete: casos borde de cada regla as-of (pipelines/asof.sql)
# el lunes de prueba es 2025-03-03.
import os

import duckdb
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8") as f:
    ASOF = f.read()
LUNES = "2025-03-03"


@pytest.fixture
def con():
    c = duckdb.connect()
    # items solo con columnas que se conocen al convocar: si una regla usara estado_item, fuentes o una
    # adjudicacion, fallaria al no encontrar la columna (H-12)
    c.execute("""create table items as select item_key, candidate_source, 'x.xlsx' as source_archivo,
            date '2026-10-02' as source_snapshot, competitivo, objeto, fecha_convocatoria + 1 as visible_desde, abierto_hasta
        from (values
            ('convocado_domingo', 'convocatorias', true, 'Bien', date '2025-03-02', date '2025-03-10'),
            ('convocado_el_lunes', 'convocatorias', true, 'Bien', date '2025-03-03', date '2025-03-10'),
            ('cierra_el_lunes', 'convocatorias', true, 'Servicio', date '2025-02-20', date '2025-03-03'),
            ('cerro_el_domingo', 'convocatorias', true, 'Servicio', date '2025-02-20', date '2025-03-02'),
            ('quedo_desierto', 'desiertos', true, 'Bien', date '2025-02-25', date '2025-03-05'),
            ('fue_anulado', 'nulos', true, 'Servicio', date '2025-02-25', date '2025-03-05'),
            ('es_obra', 'convocatorias', true, 'Obra', date '2025-02-25', date '2025-03-05'),
            ('contratacion_directa', 'convocatorias', false, 'Bien', date '2025-02-25', null),
            ('sin_fecha_de_ofertas', 'convocatorias', true, 'Bien', date '2025-02-25', null)
        ) t(item_key, candidate_source, competitivo, objeto, fecha_convocatoria, abierto_hasta)""")
    c.execute("""create table remype as select * from (values
            ('20000000001', 'a1', 'MICRO', date '2025-03-02'),
            ('20000000002', 'a2', 'MICRO', date '2025-03-03'),
            ('20000000003', 'a3', 'MICRO', date '2015-06-01'),
            ('20000000003', 'a3', 'PEQUEÑA', date '2025-03-01'),
            ('20000000004', 'a4', 'MICRO', date '2026-01-01')
        ) t(ruc, actor_id, condicion, valid_from)""")
    c.execute("""create table sanciones as select * from (values
            ('empieza_el_lunes', 'c1', 'multa', true, date '2025-03-03', date '2025-06-03'),
            ('termino_el_domingo', 'c2', 'inhabilitacion_tribunal', true, date '2024-03-01', date '2025-03-02'),
            ('termina_el_lunes', 'c3', 'inhabilitacion_tribunal', true, date '2024-03-01', date '2025-03-03'),
            ('sin_fecha_de_fin', 'c4', 'inhabilitacion_tribunal', true, date '2020-01-10', null),
            ('fechas_invertidas', 'c5', 'inhabilitacion_tribunal', true, date '2025-03-01', date '2025-02-28'),
            ('sin_ruc', null, 'inhabilitacion_judicial', false, date '2025-01-01', null)
        ) t(actor_id, codigo, tipo, aplicable, fecha_inicio, fecha_fin)""")
    c.execute("""create table sanciones_cobertura as select * from (values
            ('inhabilitacion_judicial', date '2022-10-01'), ('inhabilitacion_tribunal', date '2022-10-10'),
            ('multa', date '2022-10-03')) t(tipo, cobertura_desde)""")
    c.execute("""create table pac_lineas as select * from (values
            ('sigue', date '2026-10-02', null::date), ('se_quito', date '2026-10-02', date '2026-11-02'),
            ('nueva', date '2026-11-02', null::date)) t(linea_key, valid_from, valid_to)""")
    c.execute("""create table ofertas as select * from (values
            ('conocida_el_lunes', date '2025-03-03'), ('conocida_el_martes', date '2025-03-04')) t(oferta_key, conocida_desde)""")
    c.execute("""create table adjudicaciones as select * from (values
            ('buena_pro_conocida', date '2025-02-10'), ('buena_pro_futura', date '2025-03-20')) t(adjudicacion_key, conocida_desde)""")
    c.execute(ASOF)
    return c


def filas(con, sql):
    return {r[0] for r in con.execute(sql).fetchall()}


def test_items_abiertos(con):
    assert filas(con, f"select item_key from items_abiertos(date '{LUNES}')") == {
        "convocado_domingo", "cierra_el_lunes", "quedo_desierto", "fue_anulado"}


def test_items_abiertos_no_dependen_del_resultado(con):
    # mismos candidatos si el proceso termino adjudicado, desierto o nulo
    antes = filas(con, f"select item_key from items_abiertos(date '{LUNES}')")
    con.execute("update items set candidate_source = 'desiertos'")
    assert filas(con, f"select item_key from items_abiertos(date '{LUNES}')") == antes


def test_items_ni_un_dia_antes(con):
    # el item convocado el lunes recien aparece el martes
    assert "convocado_el_lunes" not in filas(con, f"select item_key from items_abiertos(date '{LUNES}')")
    assert "convocado_el_lunes" in filas(con, "select item_key from items_abiertos(date '2025-03-04')")


def test_mype_asof(con):
    r = dict(con.execute(f"select ruc, condicion from mype_asof(date '{LUNES}')").fetchall())
    # acreditada el mismo lunes o despues: sin informacion. con dos acreditaciones vale la ultima anterior a t
    assert r == {"20000000001": "MICRO", "20000000003": "PEQUEÑA"}
    assert filas(con, "select ruc from mype_asof(date '2015-06-01')") == set()


def test_sancionados_asof(con):
    assert filas(con, f"select actor_id from sancionados_asof(date '{LUNES}')") == {
        "empieza_el_lunes", "termina_el_lunes", "sin_fecha_de_fin"}
    assert str(con.execute("select sanciones_verificables_desde()").fetchone()[0]) == "2022-10-10"


def test_pac_visible(con):
    assert filas(con, "select linea_key from pac_visible(date '2026-10-01')") == set()
    assert filas(con, "select linea_key from pac_visible(date '2026-10-02')") == {"sigue", "se_quito"}
    assert filas(con, "select linea_key from pac_visible(date '2026-11-02')") == {"sigue", "nueva"}
    assert str(con.execute("select pac_evaluable_desde()").fetchone()[0]) == "2026-10-02"


def test_interacciones_conocidas(con):
    assert filas(con, f"select oferta_key from ofertas_conocidas(date '{LUNES}')") == {"conocida_el_lunes"}
    assert filas(con, f"select adjudicacion_key from adjudicaciones_conocidas(date '{LUNES}')") == {"buena_pro_conocida"}
