# reordenamiento por diversidad con MMR (ml/mmr.py, ADR-017), sobre casos chicos a mano
import os, sys

import numpy as np
import scipy.sparse as sp

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import mmr  # noqa: E402


def orden(out_fila):
    # del puntaje sintetico (mas alto = mas arriba) al orden de ci
    return list(np.argsort(-out_fila, kind="stable"))


def test_lambda_1_reproduce_el_orden_de_m2():
    # con lambda = 1 MMR no reordena nada: el orden tiene que ser el de M2 (puntaje descendente)
    S = np.array([[0.9, 0.1, 0.8, 0.2, 0.5]])
    Xc = sp.csr_matrix(np.eye(5, dtype=np.float32))     # items ortogonales: la similitud no influye
    out = mmr.reordenar(S, Xc, lam=1.0)
    assert orden(out[0]) == [0, 2, 4, 3, 1]             # el mismo que argsort(-S)


def test_diversidad_penaliza_un_casi_duplicado():
    # dos items casi identicos (0 y 1) en la cabeza; el segundo lugar deberia irse a uno distinto
    S = np.array([[0.90, 0.85, 0.80]])
    V = np.array([[1.0, 0.0], [0.99, 0.14], [0.0, 1.0]], dtype=np.float32)  # 0 y 1 muy parecidos; 2 distinto
    Xc = sp.csr_matrix(V)
    puro = orden(mmr.reordenar(S, Xc, lam=1.0)[0])
    diverso = orden(mmr.reordenar(S, Xc, lam=0.3)[0])
    assert puro == [0, 1, 2]                            # por relevancia pura, el casi-duplicado va segundo
    assert diverso[0] == 0 and diverso[1] == 2          # con diversidad, el segundo lugar es el item distinto


def test_el_primero_es_siempre_el_mas_relevante():
    # MMR arranca por el de mayor relevancia para cualquier lambda
    S = np.array([[0.3, 0.9, 0.5]])
    Xc = sp.csr_matrix(np.eye(3, dtype=np.float32))
    for lam in (1.0, 0.7, 0.5, 0.0):
        assert orden(mmr.reordenar(S, Xc, lam=lam)[0])[0] == 1
