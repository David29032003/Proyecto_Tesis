# repara el texto danado desde el origen: '¿' en lugar de tildes, enie, comillas o el simbolo °
#
# uso: python pipelines/reparar_texto.py
#
# idea (la misma del EDA parte 1): se arma un diccionario de palabras con tilde a partir de textos sanos
# (PAC, catalogo CUBSO y descripciones sin '¿') y se busca la palabra que encaja (M¿DICO -> MÉDICO).
# a diferencia del EDA se usan todos los textos sanos, sin muestra, y los empates se resuelven por orden
# alfabetico, para que el resultado sea siempre el mismo.
#
# salida: data/staging/_derivados/textos_reparados.parquet con (texto_original, texto_reparado), solo para
# los textos que traen '¿'. la capa plata la usa para las descripciones.

import json, os, re, sys, time
from collections import Counter

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGING = os.path.join(RAIZ, "data", "staging")

ACENTOS = "ÁÉÍÓÚÑÜ"
CON_ACENTO = re.compile(rf"\w*[{ACENTOS}]\w*")
PALABRA = re.compile(r"[\w¿]*¿[\w¿]*")

# columnas de texto que pasan a plata, por fuente
TEXTOS = {
    "convocatorias": ["DESCRIPCION_ITEM", "DESCRIPCION_PROCESO"],
    "desiertos": ["DESCRIPCION_ITEM", "DESCRIPCION_PROCESO"],
    "nulos": ["DESCRIPCION_ITEM", "DESCRIPCION_PROCESO"],
    "pac": ["DESCRIPCION_ITEM", "DESCRIPCION_PROCESO"],
}
# textos que se usan para armar el diccionario (ademas de los anteriores cuando no traen '¿')
CATALOGO = {"convocatorias": ["ITEMCUBSO"], "desiertos": ["ITEMCUBSO"], "nulos": ["ITEMCUBSO"]}


def textos_distintos(con, staging, fuente, columnas):
    carpeta = staging.replace("\\", "/")
    union = " union ".join(f'select "{c}" t from read_parquet(\'{carpeta}/{fuente}/*/*.parquet\')' for c in columnas)
    return [r[0] for r in con.execute(f"select distinct t from ({union}) where t is not null").fetchall()]


def armar_molde(sanos):
    # 'M¿DICO' -> 'MÉDICO': para cada forma con '¿' la palabra con tilde mas frecuente
    vocab = Counter(w for t in sanos for w in CON_ACENTO.findall(t.upper()))
    molde = {}
    for w, n in sorted(vocab.items(), key=lambda x: (-x[1], x[0])):
        molde.setdefault(re.sub(f"[{ACENTOS}]", "¿", w), w)
    return molde


def reparar(texto, molde):
    def arreglar(m):
        w = m.group(0)
        if len(w.replace("¿", "")) >= 2 and w in molde:     # tilde dentro de la palabra
            return molde[w]
        nucleo = w.strip("¿")                               # '¿' a los lados: eran comillas
        return " " + molde.get(nucleo, nucleo.replace("¿", " ")) + " "
    return re.sub(r"\s+", " ", PALABRA.sub(arreglar, texto.upper())).strip()


def main(staging=STAGING):
    t0 = time.time()
    salida = os.path.join(staging, "_derivados", "textos_reparados.parquet")
    con = duckdb.connect()
    danados, sanos = set(), set()
    for fuente, columnas in TEXTOS.items():
        for t in textos_distintos(con, staging, fuente, columnas):
            (danados if "¿" in t else sanos).add(t)
    for fuente, columnas in CATALOGO.items():
        sanos.update(t for t in textos_distintos(con, staging, fuente, columnas) if "¿" not in t)
    molde = armar_molde(sorted(sanos))

    originales = sorted(danados)
    reparados = [reparar(t, molde) for t in originales]
    palabras = Counter(w for t in originales for w in PALABRA.findall(t.upper()) if "¿" in w.strip("¿"))
    ok = sum(n for w, n in palabras.items() if w in molde or w.strip("¿") in molde)

    os.makedirs(os.path.dirname(salida), exist_ok=True)
    temporal = salida + ".tmp"
    pq.write_table(pa.table({"texto_original": originales, "texto_reparado": reparados}), temporal, compression="zstd")
    os.replace(temporal, salida)
    resumen = {"textos_sanos": len(sanos), "textos_danados": len(originales), "palabras_en_diccionario": len(molde),
               "palabras_danadas": sum(palabras.values()), "palabras_reparadas": ok,
               "porcentaje_reparado": round(100 * ok / max(sum(palabras.values()), 1), 1),
               "segundos": round(time.time() - t0, 1)}
    with open(salida + ".json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)
    print(resumen)
    return resumen


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
