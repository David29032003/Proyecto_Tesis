# padron reducido del RUC como fuente de region declarada (ADR-014)
#
# lo que se revisa es el supuesto temporal, que es la unica parte discutible de esta fuente: el padron es un
# snapshot del dia de descarga y se usa como si valiera desde antes de todos los cortes.

import json, os

import duckdb
import pytest

import padron_sunat as ps

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
META = os.path.join(RAIZ, "data", "gold", "padron", "meta.json")
hay_padron = pytest.mark.skipif(not os.path.exists(ps.PARQUET), reason="falta el padron (make padron)")


def test_ubigeo_cubre_los_25_departamentos():
    # los 24 departamentos mas la provincia constitucional del Callao, con codigos 01 a 25 sin huecos
    assert sorted(ps.UBIGEO_DEPTO) == [f"{k:02d}" for k in range(1, 26)]
    assert len(set(ps.UBIGEO_DEPTO.values())) == 25


def test_el_departamento_no_sale_del_campo_departamento():
    # el campo 12 del padron se llama DEPARTAMENTO pero trae numero de puerta: solo se usa el ubigeo (campo 4)
    assert ps.COL_UBIGEO == 4
    assert ps.COL_RUC == 0


@hay_padron
def test_un_ruc_no_tiene_dos_departamentos():
    con = duckdb.connect()
    con.execute("set enable_progress_bar=false")
    repetidos = con.execute(f"""
        select count(*) from (
            select ruc from read_parquet('{ps.PARQUET.replace(chr(92), '/')}')
            group by 1 having count(distinct departamento) > 1)""").fetchone()[0]
    assert repetidos == 0


@hay_padron
def test_el_padron_entra_antes_de_todos_los_cortes():
    # si entrara despues del inicio de algun corte, el filtro valid_from < t lo dejaria fuera en unos cortes y
    # dentro en otros, y la region del proveedor cambiaria de un corte a otro sin que cambie nada real
    import datetime as dt

    import protocolo
    assert dt.date.fromisoformat(ps.VALID_FROM) < protocolo.INICIO_PRIMER_CORTE


@hay_padron
@pytest.mark.skipif(not os.path.exists(META), reason="falta la validacion (make padron)")
def test_el_supuesto_temporal_esta_medido_y_se_sostiene():
    # el padron no tiene vigencias, asi que usarlo as-of es un supuesto. el control es el REMYPE, que si tiene
    # fecha: si el departamento no se moviera nunca, las dos fuentes coincidirian siempre. se exige que la
    # coincidencia sea alta y que no se degrade con la antiguedad de la acreditacion, porque una caida con los
    # anios seria la firma de proveedores que se mudaron.
    v = json.load(open(META, encoding="utf-8"))["validacion"]["coincidencia_remype"]
    assert v["n"] > 10_000, "muy pocos actores en las dos fuentes para concluir algo"
    assert v["pct"] >= 85, f"coincidencia demasiado baja: {v['pct']}%"
    por_anio = v["por_anio_acreditacion"]
    viejos = [a for a in por_anio if a["anio"] <= 2012]
    nuevos = [a for a in por_anio if a["anio"] >= 2015]
    pct = lambda xs: sum(a["pct_igual"] * a["n"] for a in xs) / sum(a["n"] for a in xs)  # noqa: E731
    # las acreditaciones viejas no coinciden menos que las nuevas: el departamento no se mueve con el tiempo
    assert pct(viejos) >= pct(nuevos) - 2, f"la coincidencia cae con la antiguedad: {pct(viejos):.1f} vs {pct(nuevos):.1f}"
