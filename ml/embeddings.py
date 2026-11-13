# embeddings densos de los items para M5 (ADR-015)
#
# uso: python ml/embeddings.py            embebe los items que falten y guarda la matriz
#      python ml/embeddings.py --probar   solo carga el modelo y embebe 100 items (para probar la instalacion)
#
# el texto es el mismo que usa el tf-idf de ml/texto.py (descripcion_item + cubso_descripcion), asi que
# x_emb_cos y x_texto_cos se diferencian solo en el espacio vectorial, no en lo que leen.
#
# el modelo es pre-entrenado y congelado: nunca ve etiquetas de este sistema. se carga por ruta de snapshot de
# la cache local y con HF_HUB_OFFLINE=1, asi queda fijado a un commit y no hay trafico de red (ADR-001).
#
# lo unico que se ajusta con datos del proyecto es la media del centrado, y se calcula con la misma restriccion
# que el tf-idf: solo items visibles antes del inicio del primer corte (protocolo.INICIO_PRIMER_CORTE).
# centrar importa: sin centrar los cosenos de e5 quedan todos entre 0.84 y 0.91 (ADR-015).
#
# salida en data/gold/embeddings/

import argparse, glob, hashlib, json, os, sys, time

import numpy as np

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import protocolo  # noqa: E402
from plata import sha256  # noqa: E402
from texto import leer_items  # noqa: E402

MODELO = "intfloat/multilingual-e5-small"
COMMIT = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
PREFIJO = "query: "          # uso documentado de e5 para similitud simetrica
MAX_TOKENS = 128             # mediana 67, p95 131: trunca la cola, no el caso tipico
LOTE = 256
DIMENSIONES = 384


def ruta_modelo():
    # snapshot de la cache de huggingface, fijado al commit. no se resuelve "main" contra la red
    base = os.path.expanduser(f"~/.cache/huggingface/hub/models--{MODELO.replace('/', '--')}")
    ruta = os.path.join(base, "snapshots", COMMIT)
    if not os.path.isdir(ruta):
        sys.exit(f"ERROR: falta el modelo en {ruta}\n"
                 f"  se descarga una vez con: huggingface-cli download {MODELO} --revision {COMMIT}")
    return ruta


def sha256_pesos(ruta):
    pesos = sorted(glob.glob(os.path.join(ruta, "*.safetensors")))
    h = hashlib.sha256()
    for p in pesos:
        h.update(sha256(p).encode())
    return h.hexdigest()


def cargar_modelo():
    from sentence_transformers import SentenceTransformer
    ruta = ruta_modelo()
    m = SentenceTransformer(ruta, device="cpu")
    m.max_seq_length = MAX_TOKENS
    return m, ruta


def main(datos=RAIZ, probar=False):
    t0 = time.time()
    silver = os.path.join(datos, "data", "silver").replace("\\", "/")
    salida = os.path.join(datos, "data", "gold", "embeddings")
    os.makedirs(salida, exist_ok=True)

    # mismo orden que ml/texto.py (order by item_key): la columna `fila` de items_indice.parquet sirve para
    # indexar tanto el tf-idf como esta matriz
    items = leer_items(silver)
    antes = items["antes"].to_numpy(dtype=bool)
    if probar:
        items, antes = items.head(100), antes[:100]
    print(f"{len(items):,} items; {antes.sum():,} visibles antes del {protocolo.INICIO_PRIMER_CORTE}")

    print("1. modelo")
    modelo, ruta = cargar_modelo()
    print(f"   {MODELO} @ {COMMIT[:8]} | dim {modelo.get_sentence_embedding_dimension()} | max_tokens {MAX_TOKENS}")

    print("2. textos distintos")
    # muchos items repiten el texto exacto: se embebe una vez cada uno y se reparte
    unicos, inverso = np.unique(items["texto"].to_numpy(), return_inverse=True)
    print(f"   {len(unicos):,} textos distintos de {len(items):,} items ({100 * len(unicos) / len(items):.0f} %)")

    print("3. embebido")
    t1 = time.time()
    U = modelo.encode([PREFIJO + t for t in unicos], batch_size=LOTE, normalize_embeddings=True,
                      show_progress_bar=False, convert_to_numpy=True).astype(np.float32)
    print(f"   {len(unicos):,} en {time.time() - t1:.0f} s ({len(unicos) / (time.time() - t1):.0f}/s)")

    print("4. centrado con los items anteriores al primer corte")
    E = U[inverso]
    media = E[antes].mean(axis=0)
    E = E - media
    normas = np.linalg.norm(E, axis=1, keepdims=True)
    E = (E / np.maximum(normas, 1e-12)).astype(np.float32)

    if probar:
        print(f"ok: {E.shape} embebido. --probar no escribe la salida real, para no dejar una matriz parcial")
        return
    print("5. guardar")
    np.save(os.path.join(salida, "items_emb.npy"), E)
    np.save(os.path.join(salida, "media.npy"), media.astype(np.float32))
    meta = {"modelo": MODELO, "commit": COMMIT, "sha256_pesos": sha256_pesos(ruta),
            "prefijo": PREFIJO, "max_tokens": MAX_TOKENS, "dimensiones": DIMENSIONES,
            "centrado_con_items_antes_de": str(protocolo.INICIO_PRIMER_CORTE),
            "items": len(items), "items_centrado": int(antes.sum()), "textos_distintos": len(unicos),
            "sha256": {f: sha256(os.path.join(salida, f)) for f in ["items_emb.npy", "media.npy"]},
            "segundos": round(time.time() - t0, 1)}
    with open(os.path.join(salida, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in meta.items() if k != "sha256"}, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("--probar", action="store_true", help="solo 100 items, para probar la instalacion")
    x = a.parse_args()
    main(probar=x.probar)
