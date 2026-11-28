# reordenamiento por diversidad con MMR (ADR-017)
#
# capa de post-procesamiento sobre el orden de M2: no entrena nada. para cada consulta toma los candidatos mejor
# puntuados por M2 y los reordena con Maximal Marginal Relevance (Carbonell y Goldstein, 1998), que en cada
# posicion elige el candidato que maximiza  lam * relevancia - (1 - lam) * max_similitud_con_lo_ya_elegido.
# la similitud es el coseno tf-idf entre items, que ya esta en data/gold/texto. con lam = 1 no reordena nada
# (recupera M2); al bajar lam entra diversidad a costa de relevancia.

import os

import numpy as np
import scipy.sparse as sp
from sklearn.preprocessing import normalize

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CABEZA = 50      # solo se reordena el top-50 de M2: mas abajo no entra al top-20 por ninguna lam razonable
PROFUNDIDAD = 20  # se eligen con MMR las primeras 20 posiciones (cubre ndcg@20 y diversidad@10); el resto sigue a M2
LAMBDAS = [1.0, 0.9, 0.8, 0.7, 0.5]


def cargar_texto(datos=RAIZ):
    import duckdb
    texto = os.path.join(datos, "data", "gold", "texto").replace("\\", "/")
    X = sp.load_npz(f"{texto}/items_tfidf.npz").tocsr()
    idx = duckdb.connect().execute(f"select item_key, fila from read_parquet('{texto}/items_indice.parquet')").df()
    return normalize(X), dict(zip(idx["item_key"], idx["fila"]))


def vectores_candidatos(df, Xn, fila_de):
    # vectores tf-idf normalizados de los candidatos de un lunes, en orden de ci
    nc = int(df["ci"].max()) + 1
    items = df.iloc[:nc]["item_key"].to_numpy()
    filas = np.array([fila_de[k] for k in items])
    return Xn[filas]


def reordenar(Smat, Xc, lam, cabeza=CABEZA, prof=PROFUNDIDAD):
    # devuelve una matriz de puntajes sinteticos (nq x nc) cuyo orden es el de MMR: mas alto = mas arriba.
    # con lam = 1 reproduce exactamente el orden de M2
    nq, nc = Smat.shape
    out = np.empty((nq, nc), dtype=np.float32)
    for q in range(nq):
        s = Smat[q]
        orden = np.argsort(-s, kind="stable")          # orden de M2 (desempate por ci)
        rank = np.empty(nc)
        rank[orden] = np.arange(nc)                     # por defecto, el rango de M2
        cab = orden[:cabeza]
        if lam < 1.0 and len(cab) > 1:
            rel = s[cab].astype(np.float64)
            lo, hi = rel.min(), rel.max()
            rel = (rel - lo) / (hi - lo) if hi > lo else np.zeros_like(rel)   # relevancia a [0,1] dentro de la consulta
            V = Xc[cab]
            sim = (V @ V.T).toarray()
            np.fill_diagonal(sim, 0.0)
            elegidos, restan, maxsim = [], list(range(len(cab))), np.zeros(len(cab))
            for paso in range(min(prof, len(cab))):
                if paso == 0:
                    i = restan[int(np.argmax(rel[restan]))]
                else:
                    puntaje = lam * rel[restan] - (1 - lam) * maxsim[restan]
                    i = restan[int(np.argmax(puntaje))]
                elegidos.append(i)
                restan.remove(i)
                maxsim = np.maximum(maxsim, sim[i])
            nueva_cabeza = cab[elegidos + restan]       # elegidos por MMR, y el resto de la cabeza en orden de M2
            rank[nueva_cabeza] = np.arange(len(cab))
        out[q] = -rank
    return out
