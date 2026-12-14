# Manifiesto unico de la corrida (dictamen H1, seccion 4).
#
# Consolida en un solo manifest.json: commit y estado del arbol, entorno, semillas, las fuentes bronze (con su
# SHA-256 completo del bronze_manifest.csv), el SHA-256 completo de 64 caracteres de cada artefacto en disco
# (silver, gold, caracteristicas por corte, modelos y predicciones), la configuracion efectiva de cada modelo y
# los comandos en orden. Sustituye las huellas de 16 caracteres de huellas_corrida.json.
#
# Uso:  python pipelines/manifiesto.py            # escribe docs/correccion/manifest.json
#       python pipelines/manifiesto.py --salida otra/ruta.json
#
# No requiere red. Recorre data/{silver,gold,experimentos}; si falta una capa, la omite y lo anota.

import argparse
import csv
import datetime as dt
import glob
import hashlib
import json
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))

CAPAS = ["silver", "gold", "experimentos"]
SALIDA = os.path.join(RAIZ, "docs", "correccion", "manifest.json")
BRONZE_CSV = os.path.join(RAIZ, "data", "manifests", "bronze_manifest.csv")


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def git(*args, strip=True):
    try:
        salida = subprocess.check_output(["git", *args], cwd=RAIZ, stderr=subprocess.DEVNULL).decode()
        return salida.strip() if strip else salida
    except Exception:
        return None


def estado_git():
    commit = git("rev-parse", "HEAD")
    # sin strip: cada linea de --porcelain es "XY path" y el primer caracter de estado es un espacio significativo
    estado = git("status", "--porcelain", strip=False) or ""
    lineas = [l for l in estado.splitlines() if l.strip()]
    sin_seguimiento = [l[3:] for l in lineas if l.startswith("??")]
    cambios = [l[3:] for l in lineas if not l.startswith("??")]
    tag = git("describe", "--tags", "--exact-match") or None
    return {
        "commit": commit, "tag": tag, "arbol_limpio": lineas == [],
        "cambios_sin_commit": cambios, "sin_seguimiento": sin_seguimiento,
    }


def entorno():
    lock = os.path.join(RAIZ, "requirements.lock")
    env = {"python": sys.version.split()[0], "so": f"{os.name} {sys.platform}"}
    for mod in ("lightgbm", "duckdb", "numpy", "pandas"):
        try:
            env[mod] = __import__(mod).__version__
        except Exception:
            pass
    if os.path.exists(lock):
        env["lock"] = "requirements.lock"
        env["lock_sha256"] = sha256(lock)
    return env


def semillas():
    # lightgbm desde el registro de m2; el bootstrap desde ml/evaluacion; los negativos son deterministas por md5
    seed_lgbm = None
    reg = os.path.join(RAIZ, "data", "experimentos", "m2", "registro.json")
    if os.path.exists(reg):
        with open(reg, encoding="utf-8") as f:
            seed_lgbm = json.load(f).get("params", {}).get("seed")
    neg = None
    try:
        import protocolo
        neg = getattr(protocolo, "NEGATIVOS_ENTRENAMIENTO", None)
    except Exception:
        pass
    return {
        "lightgbm": seed_lgbm, "bootstrap": 0, "B": 1000,
        "negativos": "deterministico: md5(actor_id|item_key|t), sin semilla aleatoria",
        "negativos_por_consulta": neg,
    }


def bronze():
    if not os.path.exists(BRONZE_CSV):
        return []
    with open(BRONZE_CSV, encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    return [{"fuente": r["fuente"], "archivo": r["archivo"], "ruta": r["ruta"], "url": r["url_origen"],
             "capturado": r["fecha_descarga"], "bytes": int(r["bytes"]) if r["bytes"] else None,
             "sha256": r["sha256"]} for r in filas]


def run_id_capa(capa):
    # el run_id de una capa: el *.json mas reciente en data/<capa>/_corridas (si existe)
    corridas = sorted(glob.glob(os.path.join(RAIZ, "data", capa, "_corridas", "*.json")))
    for ruta in reversed(corridas):
        if os.path.basename(ruta) == "determinismo.json":
            continue
        try:
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f)
            return d.get("run_id") or os.path.splitext(os.path.basename(ruta))[0]
        except Exception:
            continue
    return None


def tipo_de(rel):
    if "/features" in rel or "/features_v2" in rel:
        return "caracteristicas"
    if rel.endswith(".txt") and "modelo" in os.path.basename(rel):
        return "modelo"
    if "por_consulta" in rel:
        return "predicciones"
    if rel.startswith("data/silver"):
        return "silver"
    if rel.startswith("data/gold"):
        return "gold"
    if rel.startswith("data/experimentos"):
        return "experimento"
    return "otro"


def artefactos():
    run_ids = {capa: run_id_capa(capa) for capa in CAPAS}
    out, faltan = [], []
    for capa in CAPAS:
        base = os.path.join(RAIZ, "data", capa)
        if not os.path.isdir(base):
            faltan.append(capa)
            continue
        for ruta in sorted(glob.glob(os.path.join(base, "**", "*"), recursive=True)):
            if not os.path.isfile(ruta):
                continue
            rel = os.path.relpath(ruta, RAIZ).replace("\\", "/")
            rid = run_ids["experimentos"] if capa == "experimentos" else run_ids[capa]
            out.append({"tipo": tipo_de(rel), "ruta": rel, "run_id": rid,
                        "bytes": os.path.getsize(ruta), "sha256": sha256(ruta)})
    return out, faltan, run_ids


def config_modelos():
    # la configuracion efectiva de cada experimento, desde su registro.json, mas la lista de caracteristicas
    cfg = {}
    for reg in sorted(glob.glob(os.path.join(RAIZ, "data", "experimentos", "*", "registro.json"))):
        exp = os.path.basename(os.path.dirname(reg))
        try:
            with open(reg, encoding="utf-8") as f:
                d = json.load(f)
            cfg[exp] = {k: d[k] for k in ("params", "entrenamiento", "git_commit", "oro_run_id") if k in d}
        except Exception:
            pass
    meta = os.path.join(RAIZ, "data", "gold", "features", "_meta.json")
    if os.path.exists(meta):
        with open(meta, encoding="utf-8") as f:
            m = json.load(f)
        cfg["_caracteristicas"] = {"regla": m.get("regla"), "n": len(m.get("features", [])),
                                   "columnas": m.get("features")}
    return cfg


COMANDOS = ["make verificar", "make plata", "make oro", "make texto", "make features",
            "make baselines", "make m2", "make ablacion", "make m3",
            "make embeddings", "make m5", "make m6", "make m7",
            "make permutacion", "make diario", "make frio", "make frio-posterior",
            "make reporte", "make reproducir-cuadro7"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=SALIDA)
    args = ap.parse_args()

    print("recorriendo artefactos y calculando SHA-256 completos...", flush=True)
    arts, faltan, run_ids = artefactos()
    man = {
        "generado": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "generado_por": "pipelines/manifiesto.py",
        "nota_tag": None if estado_git().get("tag") else
                    "sin tag: etiquetar el commit final como 'bachiller-final' antes de la entrega (dictamen H1)",
        "git": estado_git(),
        "entorno": entorno(),
        "semillas": semillas(),
        "run_ids": run_ids,
        "comandos": COMANDOS,
        "bronze": bronze(),
        "config_modelos": config_modelos(),
        "artefactos": arts,
    }
    if faltan:
        man["capas_ausentes"] = faltan

    os.makedirs(os.path.dirname(args.salida), exist_ok=True)
    with open(args.salida, "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)

    nbytes = sum(a["bytes"] for a in arts)
    por_tipo = {}
    for a in arts:
        por_tipo[a["tipo"]] = por_tipo.get(a["tipo"], 0) + 1
    print(f"commit: {man['git']['commit']}  arbol_limpio: {man['git']['arbol_limpio']}")
    print(f"bronze: {len(man['bronze'])} archivos | artefactos: {len(arts)} ({por_tipo}) | {nbytes/1e6:.1f} MB")
    if faltan:
        print(f"capas ausentes: {faltan}")
    print(f"escrito: {os.path.relpath(args.salida, RAIZ)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
