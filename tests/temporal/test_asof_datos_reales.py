# pruebas temporales sobre la capa plata real (necesitan haber corrido make plata).
# recorren todos los lunes de 2019 a 2026 y revisan que ninguna regla as-of devuelva algo posterior al lunes.
import datetime as dt, hashlib, os

import duckdb
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SILVER = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
TABLAS = ["items", "remype", "sanciones", "sanciones_cobertura", "pac_lineas", "ofertas", "adjudicaciones", "actores"]

pytestmark = pytest.mark.skipif(not all(os.path.exists(f"{SILVER}/{t}.parquet") for t in TABLAS),
                                reason="falta la capa plata (correr make plata)")


def lunes(desde="2019-01-07", hasta="2026-09-28", paso=7):
    d, fin = dt.date.fromisoformat(desde), dt.date.fromisoformat(hasta)
    while d <= fin:
        yield d
        d += dt.timedelta(days=paso)


def conexion(reemplazos=None):
    c = duckdb.connect()
    for t in TABLAS:
        c.execute(f"create table {t} as select * from read_parquet('{SILVER}/{t}.parquet')")
    for sql in reemplazos or []:
        c.execute(sql)
    with open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8") as f:
        c.execute(f.read())
    return c


@pytest.fixture(scope="module")
def con():
    return conexion()


def test_candidatos_respetan_la_ventana_todos_los_lunes(con):
    tamanios = []
    for t in lunes():
        malos, n = con.execute("""
            select count(*) filter (where not (i.fecha_convocatoria < $t and $t <= i.fecha_presentacion
                                              and i.competitivo and i.objeto in ('Bien', 'Servicio'))),
                   count(*)
            from items_abiertos($t) a join items i using (item_key)""", {"t": t}).fetchone()
        assert malos == 0, f"{t}: {malos} candidatos fuera de su ventana"
        tamanios.append(n)
    assert min(tamanios) > 0
    tamanios.sort()
    # en la fase 0 la mediana era ~2 600 items de bienes y servicios abiertos por lunes
    assert 2000 < tamanios[len(tamanios) // 2] < 3200


def test_candidatos_incluyen_desiertos_y_nulos(con):
    r = dict(con.execute("""select candidate_source, count(*) from items_abiertos(date '2025-06-02') group by 1""").fetchall())
    assert r.get("desiertos", 0) > 0 and r.get("nulos", 0) > 0


def test_candidatos_no_dependen_del_resultado(con):
    # H-12: se cambian todos los resultados (estado, fuentes, adjudicaciones) y los candidatos son los mismos
    otra = conexion([
        "update items set estado_item = 'Desierto', fuentes = 'desiertos', candidate_source = 'desiertos'",
        "delete from adjudicaciones",
    ])
    for t in lunes(paso=91):
        a = {r[0] for r in con.execute("select item_key from items_abiertos($t)", {"t": t}).fetchall()}
        b = {r[0] for r in otra.execute("select item_key from items_abiertos($t)", {"t": t}).fetchall()}
        assert a == b, f"{t}: los candidatos cambiaron al cambiar el resultado"


def test_mype_nunca_usa_una_acreditacion_futura(con):
    for t in lunes(desde="2009-10-12", paso=28):
        maximo = con.execute("select max(acreditada_desde) from mype_asof($t)", {"t": t}).fetchone()[0]
        assert maximo is None or maximo < t
    # la primera acreditacion es del 15/10/2009: antes no hay ninguna MYPE
    assert con.execute("select count(*) from mype_asof(date '2009-10-12')").fetchone()[0] == 0


def test_sanciones_solo_vigentes_en_t(con):
    desde = con.execute("select sanciones_verificables_desde()").fetchone()[0]
    assert str(desde) == "2022-10-10"
    for t in lunes(desde="2022-10-10", paso=28):
        malos = con.execute("""
            select count(*) from sancionados_asof($t) s
            where not exists (select 1 from sanciones x where x.actor_id = s.actor_id and x.tipo = s.tipo and x.aplicable
                              and x.fecha_inicio <= $t and (x.fecha_fin is null or $t <= x.fecha_fin))""", {"t": t}).fetchone()[0]
        assert malos == 0


def test_pac_no_es_visible_antes_del_primer_snapshot(con):
    assert str(con.execute("select pac_evaluable_desde()").fetchone()[0]) == "2026-10-02"
    assert con.execute("select count(*) from pac_visible(date '2026-10-01')").fetchone()[0] == 0
    assert con.execute("select count(*) from pac_visible(date '2026-10-02')").fetchone()[0] > 0


def test_interacciones_conocidas_no_vienen_del_futuro(con):
    for t in lunes(paso=91):
        o = con.execute("select max(conocida_desde) from ofertas_conocidas($t)", {"t": t}).fetchone()[0]
        a = con.execute("select max(conocida_desde) from adjudicaciones_conocidas($t)", {"t": t}).fetchone()[0]
        assert o <= t and a <= t
    # una oferta solo se conoce despues de presentarse y de que cierre su item
    malos = con.execute("""select count(*) from ofertas where conocida_desde <= fecha_presentacion_oferta
                           or conocida_desde <= cierre_item or conocida_desde <= fecha_convocatoria::date""").fetchone()[0]
    assert malos == 0


def ruc_valido(ruc):
    pesos = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    return (11 - sum(int(ruc[i]) * pesos[i] for i in range(10)) % 11) % 10 == int(ruc[10])


def test_identidad_de_actores(con):
    # el actor_id se puede recalcular fuera de dbt, y el digito verificador coincide con python
    filas = con.execute("select actor_id, codigo, ruc, ruc_valido from actores where tipo_actor = 'proveedor'").fetchall()
    for actor_id, codigo, ruc, valido in filas:
        assert actor_id == "a" + hashlib.sha256(("actor:" + codigo).encode()).hexdigest()[:16]
        assert valido == ruc_valido(ruc)
