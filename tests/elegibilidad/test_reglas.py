# reglas de elegibilidad (ADR-006, rules/v1.yaml, H-05): cada regla esta documentada y ningun candidato evaluado
# (ni servido) viola una regla dura.
import os

import duckdb
import pytest
import yaml

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GOLD = os.path.join(RAIZ, "data", "gold").replace("\\", "/")
SILVER = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
REGLAS = yaml.safe_load(open(os.path.join(RAIZ, "rules", "v1.yaml"), encoding="utf-8"))
hay_oro = pytest.mark.skipif(not os.path.exists(f"{GOLD}/consultas.parquet"), reason="falta la capa oro (make oro)")


def test_cada_regla_tiene_fuente_vigencia_version_y_reason_code():
    assert REGLAS["version"] == "v1"
    ids = [r["rule_id"] for r in REGLAS["reglas"]]
    assert len(ids) == len(set(ids))
    for r in REGLAS["reglas"]:
        assert r["tipo"] in ("dura", "blanda") and r["nivel"] in ("item", "proveedor", "par")
        assert r["fuente"] and r["vigencia"] and r["como"]
        if r["tipo"] == "dura":
            assert r["reason_code"], r["rule_id"]
    # la distancia nunca es regla dura (informe, correccion a H-05)
    assert all(r["tipo"] == "blanda" for r in REGLAS["reglas"] if r["rule_id"] == "distancia")


def conexion_juguete():
    c = duckdb.connect()
    c.execute("create table interacciones (actor_id varchar, item_key varchar, conocida_desde date, attribution_rule varchar)")
    c.execute("""create table candidatos as select * from (values
                 (date '2025-06-02', 'i1'), (date '2025-06-02', 'i2'), (date '2025-06-09', 'i3')) t(lunes, item_key)""")
    c.execute("""create table elegibilidad as select * from (values
                 ('impedido', date '2025-06-02', 'no_impedido', 'no_cumple'),
                 ('libre', date '2025-06-02', 'no_impedido', 'cumple'),
                 ('libre', date '2025-06-02', 'rnp_vigente', 'no_verificable')) t(actor_id, lunes, rule_id, resultado)""")
    c.execute(open(os.path.join(RAIZ, "pipelines", "asof_oro.sql"), encoding="utf-8").read())
    return c


def test_proveedor_impedido_no_tiene_candidatos():
    c = conexion_juguete()
    assert c.execute("select count(*) from candidatos_de('impedido', date '2025-06-02')").fetchone()[0] == 0
    # una regla no verificable no quita candidatos
    assert c.execute("select count(*) from candidatos_de('libre', date '2025-06-02')").fetchone()[0] == 2
    # el impedimento es del lunes en que rige, no de otros lunes
    assert c.execute("select count(*) from candidatos_de('impedido', date '2025-06-09')").fetchone()[0] == 1


@hay_oro
def test_ninguna_consulta_es_de_un_proveedor_impedido():
    c = duckdb.connect()
    n = c.execute(f"""select count(*) from read_parquet('{GOLD}/consultas.parquet') q
                      join read_parquet('{GOLD}/elegibilidad.parquet') e using (actor_id, lunes)
                      where e.resultado = 'no_cumple'""").fetchone()[0]
    assert n == 0


@hay_oro
def test_proveedores_evaluados_no_estan_sancionados_en_su_lunes():
    # con la macro de plata, independiente de como se armo oro
    c = duckdb.connect()
    for t in ["items", "ofertas", "adjudicaciones", "remype", "sanciones", "sanciones_cobertura", "pac_lineas"]:
        c.execute(f"create view {t} as select * from read_parquet('{SILVER}/{t}.parquet')")
    c.execute(open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8").read())
    lunes = [r[0] for r in c.execute(f"""select distinct lunes from read_parquet('{GOLD}/consultas.parquet')
                                         where rol = 'evaluacion' order by 1""").fetchall()]
    for t in lunes:
        n = c.execute(f"""select count(*) from read_parquet('{GOLD}/consultas.parquet')
                          where lunes = $t and actor_id in (select actor_id from sancionados_asof($t))""",
                      {"t": t}).fetchone()[0]
        assert n == 0, f"{t}: {n} consultas de proveedores sancionados"


@hay_oro
def test_lo_evaluado_cumple_las_reglas_de_item():
    # todo par puntuado (features de evaluacion) es un candidato del lunes, es decir un item abierto,
    # competitivo y de bienes o servicios (items_abiertos)
    feats = os.path.join(GOLD, "features", "evaluacion").replace("\\", "/")
    if not os.path.isdir(feats):
        pytest.skip("faltan las features (make features)")
    c = duckdb.connect()
    for t in ["items", "ofertas", "adjudicaciones", "remype", "sanciones", "sanciones_cobertura", "pac_lineas"]:
        c.execute(f"create view {t} as select * from read_parquet('{SILVER}/{t}.parquet')")
    c.execute(open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8").read())
    for archivo in sorted(os.listdir(feats))[::8]:
        t = archivo.removeprefix("lunes=").removesuffix(".parquet")
        fuera = c.execute(f"""select count(*) from read_parquet('{feats}/{archivo}')
                              where item_key not in (select item_key from items_abiertos(date '{t}'))""").fetchone()[0]
        assert fuera == 0, f"{t}: {fuera} pares con items que no eran candidatos"
