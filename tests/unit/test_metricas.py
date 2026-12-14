# metricas de ranking (ml/evaluacion.py) sobre casos chicos calculados a mano
import os, sys

import numpy as np
import pandas as pd
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import evaluacion as ev  # noqa: E402


def lunes_de_juguete(etiquetas, gano=None):
    # una fila por (consulta, candidato), ordenadas por qi y ci, como los archivos de features
    etiquetas = np.asarray(etiquetas)
    nq, nc = etiquetas.shape
    return pd.DataFrame({"qi": np.repeat(np.arange(nq), nc), "ci": np.tile(np.arange(nc), nq),
                         "actor_id": np.repeat([f"a{q}" for q in range(nq)], nc),
                         "label": etiquetas.ravel(), "gano": (np.zeros_like(etiquetas) if gano is None else np.asarray(gano)).ravel()})


def test_ndcg_perfecto_y_peor():
    df = lunes_de_juguete([[1, 0, 0, 0]] * 2)
    perfecto = np.tile([4.0, 3, 2, 1], 2)
    m, _ = ev.metricas_lunes(df, perfecto)
    assert m["ndcg@10"].tolist() == [1.0, 1.0]
    m, _ = ev.metricas_lunes(df, np.tile([1.0, 2, 3, 4], 2))
    # el positivo queda cuarto: 1 / log2(5)
    assert m["ndcg@10"].iloc[0] == pytest.approx(1 / np.log2(5))
    assert m["hitrate@10"].iloc[0] == 1.0


def test_precision_recall_y_map():
    df = lunes_de_juguete([[1, 0, 1, 0, 0, 0]])
    m, _ = ev.metricas_lunes(df, np.array([6.0, 5, 4, 3, 2, 1]))
    assert m["precision@5"].iloc[0] == pytest.approx(2 / 5)
    assert m["recall@5"].iloc[0] == pytest.approx(1.0)
    # posiciones 1 y 3: (1/1 + 2/3) / 2
    assert m["map@10"].iloc[0] == pytest.approx((1 + 2 / 3) / 2)


def test_empates_se_rompen_por_orden_de_candidato():
    df = lunes_de_juguete([[0, 1, 0]])
    m, top = ev.metricas_lunes(df, np.zeros(3))
    assert top[0].tolist() == [0, 1, 2]
    assert m["ndcg@10"].iloc[0] == pytest.approx(1 / np.log2(3))


def test_ndcg_con_ganancia_de_gano():
    df = lunes_de_juguete([[1, 1, 0]], gano=[[0, 1, 0]])
    # el ganado (ganancia 2) arriba es lo ideal
    assert ev.metricas_lunes(df, np.array([1.0, 2, 0]))[0]["ndcg_gano@10"].iloc[0] == pytest.approx(1.0)
    assert ev.metricas_lunes(df, np.array([2.0, 1, 0]))[0]["ndcg_gano@10"].iloc[0] < 1.0


def test_lunes_incompleto_falla():
    df = lunes_de_juguete([[1, 0], [0, 1]]).iloc[:-1]
    with pytest.raises(ValueError):
        ev.metricas_lunes(df, np.zeros(3))


# ---- contrato de la rejilla (qi, ci): el conteo no basta (dictamen E3 punto 7)

def test_filas_duplicadas_fallan_aunque_el_conteo_cuadre():
    # 2x2 que repite la celda (0,1) y omite (1,0): conserva 4 filas pero no es la rejilla
    df = lunes_de_juguete([[1, 0], [0, 1]])
    df.loc[2, ["qi", "ci"]] = [0, 1]   # la fila (1,0) pasa a ser otra (0,1)
    with pytest.raises(ValueError):
        ev.metricas_lunes(df, np.zeros(4))


def test_filas_permutadas_fallan():
    # el mismo lunes pero con dos filas intercambiadas: el reshape asignaria el puntaje al candidato equivocado
    df = lunes_de_juguete([[1, 0], [0, 1]])
    df.iloc[[1, 2]] = df.iloc[[2, 1]].values
    with pytest.raises(ValueError):
        ev.metricas_lunes(df, np.zeros(4))


def _lunes_crudo(qi, ci):
    # construye un lunes con los indices (qi, ci) dados, sin exigir que formen la rejilla
    n = len(qi)
    return pd.DataFrame({"qi": qi, "ci": ci, "actor_id": [f"a{q}" for q in qi],
                         "label": np.zeros(n), "gano": np.zeros(n)})


def test_bloques_permutados_fallan_aunque_el_conteo_cuadre():
    # qi = (1,1,0,0): dos bloques completos pero fuera de orden; el reshape los asigna a la consulta equivocada
    df = _lunes_crudo([1, 1, 0, 0], [0, 1, 0, 1])
    with pytest.raises(ValueError):
        ev.metricas_lunes(df, np.zeros(4))


def test_consulta_ausente_y_repetida_falla():
    # qi = (0,0,2,2,2,2): falta la consulta 1 y sobra la 2; conserva nq*nc = 3x2 = 6 filas
    df = _lunes_crudo([0, 0, 2, 2, 2, 2], [0, 1, 0, 1, 0, 1])
    with pytest.raises(ValueError):
        ev.metricas_lunes(df, np.zeros(6))


def test_rejilla_vacia_falla():
    # contrato de la rejilla vacia: error explicito, no una matriz silenciosa
    df = _lunes_crudo([], [])
    with pytest.raises(ValueError):
        ev.metricas_lunes(df, np.zeros(0))


def test_consulta_sin_positivos_da_ndcg_cero():
    # una consulta sin ningun positivo: ndcg y recall definidos en 0, sin dividir por cero
    df = lunes_de_juguete([[0, 0, 0]])
    m, _ = ev.metricas_lunes(df, np.array([3.0, 2, 1]))
    assert m["ndcg@10"].iloc[0] == 0.0 and m["recall@10"].iloc[0] == 0.0 and m["hitrate@10"].iloc[0] == 0.0


# ---- union de la comparacion: claves unicas y conjuntos iguales (dictamen G2)

def _resultados(claves, valores):
    # un dataframe por consulta como el que produce resumen por corte
    corte, lunes, actor = zip(*claves)
    return pd.DataFrame({"corte": corte, "lunes": lunes, "actor_id": actor, "ndcg@10": valores})


def test_comparar_pareada_simple():
    a = _resultados([("C1", "2024-01-01", "a"), ("C1", "2024-01-01", "b")], [0.6, 0.4])
    b = _resultados([("C1", "2024-01-01", "a"), ("C1", "2024-01-01", "b")], [0.5, 0.1])
    r = ev.comparar(a, b)["C1"]
    assert r["a"] == pytest.approx(0.5) and r["b"] == pytest.approx(0.3)
    assert r["media"] == pytest.approx(0.2)


def test_comparar_clave_ausente_falla():
    a = _resultados([("C1", "2024-01-01", "a"), ("C1", "2024-01-01", "b")], [0.6, 0.4])
    b = _resultados([("C1", "2024-01-01", "a")], [0.5])
    with pytest.raises(ValueError):
        ev.comparar(a, b)


def test_comparar_clave_duplicada_falla():
    a = _resultados([("C1", "2024-01-01", "a"), ("C1", "2024-01-01", "a")], [0.6, 0.4])
    b = _resultados([("C1", "2024-01-01", "a")], [0.5])
    with pytest.raises(ValueError):
        ev.comparar(a, b)


def test_gini():
    assert ev.gini([1, 1, 1, 1]) == pytest.approx(0.0)
    assert ev.gini([0, 0, 0, 10]) == pytest.approx(0.75)


def test_bootstrap_por_grupo():
    r = ev.bootstrap([1.0, 1.0, 0.0, 0.0], ["a", "a", "b", "b"], B=500)
    assert r["media"] == 0.5 and r["n_proveedores"] == 2
    assert r["ic95"][0] <= 0.5 <= r["ic95"][1]
    r = ev.bootstrap([0.3] * 10, list("abcdefghij"), B=200)
    assert r["ic95"] == pytest.approx([0.3, 0.3])
