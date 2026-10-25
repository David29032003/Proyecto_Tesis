# texto de los items: tf-idf, grupos de rubro y vectores reducidos (svd)
#
# uso: python ml/texto.py
#
# todo se ajusta solo con items visibles antes del inicio del primer corte (protocolo.INICIO_PRIMER_CORTE), asi
# ninguna corrida usa vocabulario ni grupos sacados de items posteriores a su corte (ADR-010). despues se aplica
# a todos los items.
#
#   tf-idf     descripcion del item + nombre CUBSO. sirve para la similitud de texto (M1, M2)
#   grupos     300 grupos de rubro: k-means sobre el nombre CUBSO. el codigo CUBSO de los datos es plano (8 digitos,
#              ~34 mil codigos y el 41 % aparece una sola vez), asi que hace falta una agrupacion mas gruesa
#   svd        64 dimensiones del tf-idf, para la torre del item del modelo de dos torres (M3)
#
# salida en data/gold/texto/

import json, os, sys, time

import duckdb
import joblib
import numpy as np
import scipy.sparse as sp
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
import protocolo  # noqa: E402
from plata import sha256  # noqa: E402

PARADAS = """de la el los las y en para del por con a al un una unos unas que se su sus o u e como mas sin segun sobre
entre otros otro otra otras este esta estos estas ese esa lo le les nro num tipo cada todo toda todos todas""".split()
GRUPOS = 300
DIMENSIONES = 64


def leer_items(silver):
    con = duckdb.connect()
    return con.execute(f"""
        select item_key, visible_desde < date '{protocolo.INICIO_PRIMER_CORTE}' as antes,
            coalesce(descripcion_item, '') || ' ' || coalesce(cubso_descripcion, '') as texto,
            case when cubso_descripcion is null or cubso_descripcion in ('NO DISPONIBLE', '-1') then descripcion_item
                 else cubso_descripcion end as texto_rubro
        from read_parquet('{silver}/items.parquet') order by item_key""").df()


def main(datos=RAIZ):
    t0 = time.time()
    silver = os.path.join(datos, "data", "silver").replace("\\", "/")
    salida = os.path.join(datos, "data", "gold", "texto")
    os.makedirs(salida, exist_ok=True)
    items = leer_items(silver)
    antes = items["antes"].to_numpy(dtype=bool)
    print(f"{len(items):,} items; {antes.sum():,} visibles antes del {protocolo.INICIO_PRIMER_CORTE}")

    print("1. tf-idf")
    vec = TfidfVectorizer(strip_accents="unicode", lowercase=True, token_pattern=r"(?u)\b[a-z]{3,}\b",
                          stop_words=PARADAS, min_df=5, max_df=0.2, max_features=50_000, sublinear_tf=True,
                          dtype=np.float32)
    vec.fit(items.loc[antes, "texto"])
    X = vec.transform(items["texto"]).tocsr()

    print("2. grupos de rubro")
    rubros = items.loc[antes, "texto_rubro"].drop_duplicates()
    R = normalize(vec.transform(rubros))
    km = MiniBatchKMeans(n_clusters=GRUPOS, random_state=0, batch_size=4096, n_init=3).fit(R)
    unicos, inverso = np.unique(items["texto_rubro"].to_numpy(), return_inverse=True)
    grupo = km.predict(normalize(vec.transform(unicos)))[inverso].astype(np.int16)

    print("3. svd")
    rng = np.random.default_rng(0)
    filas_ajuste = rng.choice(np.flatnonzero(antes), size=min(200_000, int(antes.sum())), replace=False)
    svd = TruncatedSVD(n_components=DIMENSIONES, random_state=0).fit(X[np.sort(filas_ajuste)])
    Z = normalize(svd.transform(X)).astype(np.float32)

    print("4. guardar")
    sp.save_npz(os.path.join(salida, "items_tfidf.npz"), X)
    np.save(os.path.join(salida, "items_svd.npy"), Z)
    indice = items[["item_key"]].assign(fila=np.arange(len(items), dtype=np.int32), grupo=grupo)
    duckdb.connect().execute(f"copy (select * from indice) to '{salida}/items_indice.parquet' (format parquet)".replace("\\", "/"))
    joblib.dump({"vectorizador": vec, "kmeans": km, "svd": svd}, os.path.join(salida, "modelos_texto.joblib"))
    tam = np.bincount(grupo, minlength=GRUPOS)
    meta = {"ajustado_con_items_antes_de": str(protocolo.INICIO_PRIMER_CORTE), "items": len(items),
            "items_ajuste": int(antes.sum()), "vocabulario": len(vec.vocabulary_), "grupos": GRUPOS,
            "rubros_para_grupos": len(rubros), "items_por_grupo_mediana": int(np.median(tam)),
            "items_por_grupo_max": int(tam.max()), "svd_dimensiones": DIMENSIONES,
            "svd_varianza_explicada": round(float(svd.explained_variance_ratio_.sum()), 3),
            "sha256": {f: sha256(os.path.join(salida, f)) for f in
                       ["items_tfidf.npz", "items_svd.npy", "items_indice.parquet"]},
            "segundos": round(time.time() - t0, 1)}
    with open(os.path.join(salida, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in meta.items() if k != "sha256"}, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
