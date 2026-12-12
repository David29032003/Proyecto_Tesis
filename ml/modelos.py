# modelos de la escalera (ADR-007, ADR-010): referencias, M0, M1 y M2. M3 esta en ml/dos_torres.py
#
# todos reciben las features de un lunes (ml/features.py) y devuelven un puntaje por fila; mas alto = mas arriba.

import os, sys

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
import protocolo  # noqa: E402
from features import CATEGORICAS, FEATURES  # noqa: E402


def recencia(df):
    # desempate de M0: primero lo publicado mas recientemente. es tan chico que no cambia el orden entre puntajes
    # distintos (la menor diferencia entre dos log1p de conteos de hasta ~15 mil es ~7e-5)
    return 1e-6 * (1 - np.minimum(df["i_dias_visible"].to_numpy(), 999) / 1000)


def aleatorio(df):
    h = pd.util.hash_pandas_object(df[["actor_id", "item_key"]], index=False).to_numpy()
    return (h % 1_000_003) / 1_000_003


def popularidad_global(df):
    return df["pop_global"].to_numpy() + recencia(df)


def m0(df):
    return df["m0_pop"].to_numpy() + recencia(df)


M1_GRILLA = [{"texto": a, "historial": b, "geografia": c, "popularidad": d}
             for a in (0.5, 1, 2) for b in (0.5, 1, 2) for c in (0.25, 0.5) for d in (0.1, 0.5)]


def m1(df, w):
    # contenido con pesos fijos: texto + coincidencia de rubro, grupo y entidad + geografia + monto + M0 normalizado
    pop = df["m0_pop"].to_numpy()
    maximo = df.groupby("qi", sort=False)["m0_pop"].transform("max").to_numpy()
    m0n = np.divide(pop, maximo, out=np.zeros_like(pop), where=maximo > 0)
    historial = (0.5 * (df["x_cubso_n"].to_numpy() > 0) + df["x_grupo_share"].fillna(0).to_numpy()
                 + 0.5 * (df["x_entidad_n"].to_numpy() > 0))
    return (w["texto"] * df["x_texto_cos"].to_numpy() + w["historial"] * historial
            + w["geografia"] * df["x_depto_share"].fillna(0).to_numpy()
            + 0.25 * df["x_monto_en_rango"].fillna(0).to_numpy() + w["popularidad"] * m0n + recencia(df))


# ---------------------------------------------------------------- M2: LightGBM con LambdaRank

PARAMS_M2 = {"objective": "lambdarank", "metric": "ndcg", "eval_at": [10], "learning_rate": 0.05,
             "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1, "lambdarank_truncation_level": 20,
             "seed": 0, "deterministic": True, "force_row_wise": True, "num_threads": 8, "verbose": -1}
M2_GRILLA = [{"num_leaves": a, "min_data_in_leaf": b} for a in (31, 63) for b in (50, 200)]
RONDAS, PACIENCIA, SEMANAS_VALIDACION_INTERNA = 1000, 50, 6


def datos_entrenamiento(corte, carpeta, columnas=FEATURES, llaves=()):
    # lunes de entrenamiento del corte, solo con lo que ya se sabia en c (ADR-010): items cerrados antes de c y
    # ofertas conocidas hasta c. las consultas que se quedan sin positivos salen.
    c = pd.Timestamp(protocolo.inicio_de(corte))
    lunes = protocolo.lunes_de_entrenamiento(corte)
    partes = []
    for t in lunes:
        # entrenamiento por corte (dictamen E3 punto 1): la muestra ya se eligio as-of c
        ruta = os.path.join(carpeta, "entrenamiento", f"corte={corte}", f"lunes={t}.parquet")
        d = pq.read_table(ruta, columns=["lunes", "qi", "label", "oferta_conocida_desde", "abierto_hasta"]
                          + list(llaves) + list(columnas)).to_pandas(date_as_object=False)
        partes.append(d)
    df = pd.concat(partes, ignore_index=True)
    df = df[df["abierto_hasta"] + pd.Timedelta(days=1) <= c].copy()
    df["y"] = ((df["label"] == 1) & (df["oferta_conocida_desde"] <= c)).astype(int)
    df["grupo_q"] = df["lunes"].dt.strftime("%Y%m%d") + "|" + df["qi"].astype(str)
    con_pos = df.groupby("grupo_q", sort=False)["y"].transform("max") > 0
    df = df[con_pos].reset_index(drop=True)
    corte_valid = pd.Timestamp(lunes[-SEMANAS_VALIDACION_INTERNA])
    return df[df["lunes"] < corte_valid].reset_index(drop=True), df[df["lunes"] >= corte_valid].reset_index(drop=True)


def dataset(df, columnas):
    tam = df.groupby("grupo_q", sort=False).size().to_numpy()
    cat = [c for c in CATEGORICAS if c in columnas]
    return lgb.Dataset(df[list(columnas)], label=df["y"], group=tam, categorical_feature=cat, free_raw_data=False)


def entrenar_m2(entren, valid, params, columnas=FEATURES, rondas=None):
    p = {**PARAMS_M2, **params}
    dtr = dataset(entren, columnas)
    if rondas:
        modelo = lgb.train(p, dtr, num_boost_round=rondas)
    else:
        dva = dataset(valid, columnas)
        modelo = lgb.train(p, dtr, num_boost_round=RONDAS, valid_sets=[dva],
                           callbacks=[lgb.early_stopping(PACIENCIA, verbose=False)])
    info = {"filas": len(entren), "consultas": int(entren["grupo_q"].nunique()), "positivos": int(entren["y"].sum()),
            "filas_validacion": len(valid), "mejor_iteracion": int(modelo.best_iteration or modelo.current_iteration())}
    return modelo, info


def puntaje_m2(modelo, df, columnas=FEATURES):
    return modelo.predict(df[list(columnas)], num_iteration=modelo.best_iteration or None)
