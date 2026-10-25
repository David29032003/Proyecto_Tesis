# capa plata: staging -> data/silver
#
# uso: python pipelines/plata.py
#
# pasos:
#   1. repara el texto con '¿' (pipelines/reparar_texto.py)
#   2. dbt build: catalogos (seeds), modelos de plata y sus pruebas (carpeta dbt/)
#   3. carga las reglas as-of (pipelines/asof.sql) en data/silver/plata.duckdb
#   4. valida los contratos con pandera (pipelines/contratos.py)
#   5. deja el registro de la corrida en data/silver/_corridas/<run_id>.json: commit de git, versiones,
#      sha-256 del manifest, huella de contenido de cada tabla y resultado de las pruebas
# si una prueba falla, se detiene y no escribe el registro como valido.

import datetime as dt, glob, hashlib, json, os, platform, subprocess, sys, time

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
import contratos, reparar_texto  # noqa: E402


def huella_contenido(con, ruta):
    # huella que no depende del orden de las filas: cantidad de filas y suma de los hash de cada fila
    n, h = con.execute(f"select count(*), coalesce(sum(hash(t))::varchar, '0') from read_parquet('{ruta}') t").fetchone()
    return f"{n}:{h}"


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def correr_dbt(datos, destino_dbt):
    # dbt se corre con la carpeta de datos como directorio actual: las rutas de dbt/ son relativas a ella
    from dbt.cli.main import dbtRunner
    os.environ["DO_NOT_TRACK"] = "1"
    previo = os.getcwd()
    os.chdir(datos)
    try:
        r = dbtRunner().invoke(["build", "--project-dir", os.path.join(RAIZ, "dbt"),
                                "--profiles-dir", os.path.join(RAIZ, "dbt"),
                                "--target-path", os.path.join(destino_dbt, "target"),
                                "--log-path", os.path.join(destino_dbt, "logs")])
    finally:
        os.chdir(previo)
    estados = {}
    for x in (r.result or []):
        estados[str(x.status)] = estados.get(str(x.status), 0) + 1
    return r.success, estados


def construir(datos=RAIZ):
    # datos: carpeta que contiene data/staging y data/manifests (la raiz del proyecto, o una copia temporal)
    t0 = time.time()
    silver = os.path.join(datos, "data", "silver")
    os.makedirs(silver, exist_ok=True)
    corrida = {"run_id": dt.datetime.now().strftime("%Y%m%dT%H%M%S"),
               "inicio": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "git_commit": git("rev-parse", "HEAD"), "git_cambios_sin_commit": bool(git("status", "--porcelain")),
               "python": platform.python_version(), "duckdb": duckdb.__version__}
    try:
        import dbt.version, pandera
        corrida.update({"dbt": dbt.version.__version__, "pandera": pandera.__version__})
    except ImportError:
        pass
    corrida["manifest_sha256"] = sha256(os.path.join(datos, "data", "manifests", "bronze_manifest.csv"))
    staging = os.path.join(datos, "data", "staging")
    corrida["staging"] = {os.path.relpath(p, staging).replace("\\", "/"): json.load(open(p, encoding="utf-8"))["sha256_parquet"]
                          for p in sorted(glob.glob(os.path.join(staging, "*", "snapshot=*", "*.parquet.json")))}

    print("1. reparar texto")
    corrida["texto"] = reparar_texto.main(staging)

    print("2. dbt build")
    ok, estados = correr_dbt(datos, os.path.join(datos, "data", "silver", "_dbt"))
    corrida["dbt"] = estados
    if not ok:
        sys.exit(f"ERROR: dbt build fallo {estados} (detalle arriba)")

    print("3. reglas as-of")
    with open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8") as f:
        sql = f.read()
    previo = os.getcwd()
    os.chdir(datos)
    try:
        con = duckdb.connect(os.path.join(silver, "plata.duckdb"))
        con.execute(sql)
        corrida["pac_evaluable_desde"] = str(con.execute("select pac_evaluable_desde()").fetchone()[0])
        corrida["sanciones_verificables_desde"] = str(con.execute("select sanciones_verificables_desde()").fetchone()[0])
        con.close()
    finally:
        os.chdir(previo)

    print("4. contratos (pandera)")
    resultados = contratos.main(carpeta=silver)
    corrida["contratos"] = {r["tabla"]: ("ok" if not r["errores"] else r["errores"]) for r in resultados}
    if any(r["errores"] for r in resultados):
        sys.exit("ERROR: hay tablas que no cumplen su contrato")

    print("5. huellas de plata")
    con = duckdb.connect()
    corrida["plata"] = {}
    for ruta in sorted(glob.glob(os.path.join(silver, "*.parquet"))):
        corrida["plata"][os.path.basename(ruta)] = {"contenido": huella_contenido(con, ruta.replace("\\", "/")),
                                                     "sha256": sha256(ruta)}
    corrida["segundos"] = round(time.time() - t0, 1)
    carpeta = os.path.join(silver, "_corridas")
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, corrida["run_id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(corrida, f, ensure_ascii=False, indent=2)
    print(f"listo en {corrida['segundos']} s; registro en data/silver/_corridas/{corrida['run_id']}.json")
    return corrida


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    construir()
