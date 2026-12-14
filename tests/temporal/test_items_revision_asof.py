# Regresion del dictamen A1: dos capturas del mismo item y la decision en t.
#
# Un item puede aparecer en varias capturas/fuentes con atributos distintos (p. ej. una revision posterior que
# prorroga el cierre y edita la descripcion). silver.items conserva una sola version. Esta prueba comprueba:
#
#   1. Bajo la regla de produccion (prioridad, luego _snapshot desc = la captura mas reciente), anadir una captura
#      posterior que prorroga el cierre CAMBIA la decision en t: el item pasa a estar abierto en una fecha en la que,
#      segun la captura original, ya habia cerrado. Es la exposicion que describe A1.
#   2. Bajo la politica conservadora (la version con el cierre mas temprano), anadir la captura posterior NO cambia
#      la decision en t. Es la politica que usa la prueba de sensibilidad (docs/correccion/disponibilidad_items.md).
#
# El lunes de decision es 2025-03-15. El item "X" se convoca el 2025-03-01; la captura original lo cierra el
# 2025-03-10 (ya cerrado el 15) y una revision posterior lo prorroga al 2025-03-20 (abierto el 15).

import os

import duckdb
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8") as f:
    ASOF = f.read()
LUNES = "2025-03-15"

# capturas crudas: item_key, fuente, prioridad, snapshot, convocatoria, cierre (abierto_hasta), descripcion
CAPTURA_ORIGINAL = ("X", "convocatorias", 1, "2026-10-02", "2025-03-01", "2025-03-10", "original")
CAPTURA_POSTERIOR = ("X", "convocatorias", 1, "2026-10-18", "2025-03-01", "2025-03-20", "editada")
CONTROL = ("Y", "convocatorias", 1, "2026-10-02", "2025-02-01", "2025-03-20", "control")

SELECCION = {
    # regla de produccion (items.sql): prioridad, luego la captura mas reciente
    "produccion": "order by prioridad, snapshot desc",
    # politica conservadora (A1): el cierre mas temprano disponible
    "conservadora": "order by prioridad, cierre asc, snapshot asc",
}


def decision(capturas, regla):
    # deduplica las capturas con la 'regla' dada y devuelve los item_key abiertos el lunes de decision
    c = duckdb.connect()
    c.execute("""create table versiones (item_key text, fuente text, prioridad int, snapshot date,
                 convocatoria date, cierre date, descripcion text)""")
    c.executemany("insert into versiones values (?,?,?,?,?,?,?)", capturas)
    c.execute(f"""create table items as
        select item_key, fuente as candidate_source, 'x.xlsx' as source_archivo, snapshot as source_snapshot,
               true as competitivo, 'Bien' as objeto, convocatoria + 1 as visible_desde, cierre as abierto_hasta
        from (select *, row_number() over (partition by item_key {SELECCION[regla]}) rn from versiones)
        where rn = 1""")
    # las macros de asof.sql se enlazan contra estas tablas al crearse; aqui solo interesa items, el resto va vacio
    c.execute("create table remype (ruc text, actor_id text, condicion text, valid_from date)")
    c.execute("create table sanciones (actor_id text, codigo text, tipo text, aplicable bool, fecha_inicio date, fecha_fin date)")
    c.execute("create table sanciones_cobertura (tipo text, cobertura_desde date)")
    c.execute("create table pac_lineas (linea_key text, valid_from date, valid_to date)")
    c.execute("create table ofertas (oferta_key text, conocida_desde date)")
    c.execute("create table adjudicaciones (adjudicacion_key text, conocida_desde date)")
    c.execute(ASOF)
    abiertos = {r[0] for r in c.execute(f"select item_key from items_abiertos(date '{LUNES}')").fetchall()}
    c.close()
    return abiertos


def test_produccion_la_captura_posterior_cambia_la_decision():
    # solo la captura original: X ya cerro el 2025-03-10, no es candidato el 15
    assert decision([CAPTURA_ORIGINAL, CONTROL], "produccion") == {"Y"}
    # al anadir la captura posterior, la regla _snapshot desc toma el cierre prorrogado y X aparece abierto: fuga
    assert decision([CAPTURA_ORIGINAL, CAPTURA_POSTERIOR, CONTROL], "produccion") == {"X", "Y"}


def test_conservadora_la_captura_posterior_no_cambia_la_decision():
    # la politica conservadora se queda con el cierre mas temprano: la decision en t es la misma con o sin la
    # captura posterior
    solo_original = decision([CAPTURA_ORIGINAL, CONTROL], "conservadora")
    con_posterior = decision([CAPTURA_ORIGINAL, CAPTURA_POSTERIOR, CONTROL], "conservadora")
    assert solo_original == con_posterior == {"Y"}


def test_control_no_se_ve_afectado():
    # Y tiene una sola version y esta abierto en ambas reglas
    assert "Y" in decision([CAPTURA_ORIGINAL, CAPTURA_POSTERIOR, CONTROL], "produccion")
    assert "Y" in decision([CAPTURA_ORIGINAL, CAPTURA_POSTERIOR, CONTROL], "conservadora")
