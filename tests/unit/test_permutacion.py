# pruebas de ml/permutacion.py (ADR-011, estudio 1). no necesitan datos: arman un caso de juguete
import os, sys

import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import permutacion as pm  # noqa: E402


def juguete(consultas=20, candidatos=5):
    filas = [{"grupo_q": f"g{q}", "y": int(c == q % candidatos), "a": q + c / 10, "b": -q}
             for q in range(consultas) for c in range(candidatos)]
    return pd.DataFrame(filas)


def test_barajar_deja_los_positivos_en_su_consulta():
    df = juguete()
    out = pm.barajar_etiquetas(df)
    pd.testing.assert_series_equal(df.groupby("grupo_q")["y"].sum(), out.groupby("grupo_q")["y"].sum())
    # y cambia a que candidato le toca: con 20 consultas de 5 candidatos no salir ninguno movido es imposible
    assert (df["y"].to_numpy() != out["y"].to_numpy()).any()


def test_barajar_es_determinista():
    df = juguete()
    assert (pm.barajar_etiquetas(df, 3)["y"].to_numpy() == pm.barajar_etiquetas(df, 3)["y"].to_numpy()).all()
    assert (pm.barajar_etiquetas(df, 3)["y"].to_numpy() != pm.barajar_etiquetas(df, 4)["y"].to_numpy()).any()


def test_permutar_conserva_los_valores_y_la_relacion_entre_columnas():
    df = juguete()
    out = pm.permutar(df, ["a", "b"])
    assert sorted(out["a"]) == sorted(df["a"])
    de_la_misma_fila = dict(zip(df["a"], df["b"]))
    assert all(de_la_misma_fila[a] == b for a, b in zip(out["a"], out["b"]))
    assert (out["y"].to_numpy() == df["y"].to_numpy()).all()


def test_los_nulos_quedan_ultimos_en_las_dos_direcciones():
    df = pd.DataFrame({"x": [1.0, np.nan, 3.0]})
    for signo in (1, -1):
        assert np.argsort(-pm.puntaje_feature(df, "x", signo))[-1] == 1


def test_correlacion_de_orden():
    assert pm.correlacion_de_orden([1, 2, 3], [10, 20, 30]) == 1.0
    assert pm.correlacion_de_orden([1, 2, 3], [30, 20, 10]) == -1.0
