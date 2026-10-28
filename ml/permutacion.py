# prueba de permutacion sobre M2 (ADR-011, estudio 1)
#
# las pruebas de tests/temporal revisan la capa oro y las features, pero ninguna revisa el modelo ya entrenado.
# estas tres si. son un diagnostico: no eligen nada ni cambian ningun modelo. las usa ml/experimento.py.
#
#   barajar_etiquetas  cambia a que candidato le toca el 1 dentro de cada consulta de entrenamiento. con eso no
#                      queda nada que aprender, asi que un M2 reentrenado tiene que quedar al nivel del azar.
#                      si queda por encima, alguna feature trae la etiqueta adentro
#   puntaje_feature    ordena con una sola feature, en las dos direcciones. una feature que sola llegue al nivel
#                      del baseline es sospechosa, salvo la de texto, que es la senal principal y ya se sabia
#   permutar           baraja una familia entera entre las filas del lunes y se vuelve a puntuar con el M2 ya
#                      entrenado. da una importancia que no depende de reentrenar, para contrastar con la ablacion

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def barajar_etiquetas(df, semilla=0):
    # las filas vienen agrupadas por consulta, asi que ordenar por (grupo, azar) baraja dentro de cada una sin
    # mover ninguna fila de consulta. cada consulta conserva cuantos positivos tenia
    g = pd.factorize(df["grupo_q"], sort=False)[0]
    rng = np.random.default_rng(semilla)
    orden = np.lexsort((rng.random(len(g)), g))
    return df.assign(y=df["y"].to_numpy()[orden])


def puntaje_feature(df, columna, signo=1):
    # los nulos quedan ultimos en las dos direcciones, para no premiar a la feature por no estar
    v = signo * df[columna].to_numpy(dtype=np.float64)
    return np.where(np.isnan(v), -np.inf, v)


def permutar(df, columnas, semilla=0):
    # una sola permutacion para toda la familia: entre sus columnas la relacion se mantiene, lo que se rompe es
    # la relacion con el par proveedor x item
    rng = np.random.default_rng(semilla)
    idx = rng.permutation(len(df))
    return df.assign(**{c: df[c].to_numpy()[idx] for c in columnas})


def correlacion_de_orden(a, b):
    return float(spearmanr(a, b).statistic)
