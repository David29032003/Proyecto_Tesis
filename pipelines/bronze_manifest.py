# genera y verifica el manifest de la capa bronze
#
# uso:
#   python pipelines/bronze_manifest.py            agrega al manifest los archivos nuevos
#   python pipelines/bronze_manifest.py verificar  vuelve a calcular los hashes y avisa si algo cambio
#
# salida:
#   data/manifests/bronze_manifest.csv                         una fila por archivo
#   data/manifests/<fuente>/snapshot=<fecha>/<archivo>.json    un manifest por archivo

import csv, datetime as dt, glob, hashlib, json, os, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRONZE = os.path.join(RAIZ, "data", "bronze")
MANIFESTS = os.path.join(RAIZ, "data", "manifests")
CSV_MANIFEST = os.path.join(MANIFESTS, "bronze_manifest.csv")
VERSION_SCRIPT = "bronze_manifest.py v2"   # v2: formato zip y fuente sunat (ADR-014)

# enlaces tomados del portal CONOSCE datos abiertos (consultado el 2026-10-11 y 2026-10-18)
BASE_ARCHIVOS = "https://conosce.osce.gob.pe/buscador/assets/67ae6c4a/reportes"
BASE_PAGINA = "https://bi.seace.gob.pe/pentaho/api/repos/%3Apublic%3Aportal%3Adataset.html/content?userid=public&password=key&pagina="
DICCIONARIO = "https://tinyurl.com/conoscediccionarioopendata"
# fuente -> (carpeta en el servidor, pagina del portal)
PORTAL = {
    "pac": ("pac", "pac"),
    "convocatorias": ("convocatorias", "convocatorias"),
    "adjudicaciones": ("adjudicaciones", "adjudicaciones"),
    "ofertantes": ("postor", "postores"),
    "proveedores": ("proveedores", "proveedores"),
    "entidades": ("entidadescontratantes", "entidades"),
    "desiertos": ("desiertos", "desiertos"),
    "nulos": ("nulos", "nulos"),
    "consorcios": ("consorcios", "proveedores"),
    "sanciones": ("sancionados", "penalidades"),
}
# padron reducido del RUC (SUNAT), fuera del portal CONOSCE (ADR-014)
SUNAT_ARCHIVO = "http://www2.sunat.gob.pe/padron_reducido_ruc.zip"
SUNAT_PAGINA = "https://orientacion.sunat.gob.pe/padron-reducido-del-ruc-para-descarga"
# los csv de sanciones estan en carpetas distintas del servidor
CARPETA_SANCIONES = {"sancionados.csv": "sancionados", "sancionados_multa.csv": "sancionados",
                     "inhabilitaciones_judiciales.csv": "inhabilitaciones"}

CAMPOS = ["fuente", "snapshot", "archivo", "ruta", "url_origen", "pagina_portal", "url_verificada_en",
          "fecha_descarga", "bytes", "sha256", "formato", "filas", "columnas", "huella_esquema",
          "paginas", "version_script"]


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def formato(ruta):
    # se mira el contenido, no solo la extension. un xlsx tambien empieza con PK, asi que para distinguirlo
    # de un zip cualquiera se busca el [Content_Types].xml que solo trae el formato de office
    with open(ruta, "rb") as f:
        inicio = f.read(4)
    if inicio == b"PK\x03\x04":
        import zipfile
        with zipfile.ZipFile(ruta) as zf:
            return "xlsx (zip)" if "[Content_Types].xml" in zf.namelist() else "zip"
    if inicio == b"%PDF":
        return "pdf"
    return "texto"


def url_de(fuente, archivo):
    if fuente == "sunat":
        return SUNAT_ARCHIVO, SUNAT_PAGINA
    if fuente not in PORTAL:
        return "", ""                      # remype: no se registro la url al descargar
    carpeta, pagina = PORTAL[fuente]
    if archivo.lower().startswith("diccionario"):
        return DICCIONARIO, BASE_PAGINA + pagina
    if archivo == "README.txt":
        return "(texto copiado de la pagina del portal)", BASE_PAGINA + pagina
    if fuente == "sanciones":
        if archivo.endswith(".pdf"):
            return f"{BASE_ARCHIVOS}/{archivo}", BASE_PAGINA + pagina
        return f"{BASE_ARCHIVOS}/{CARPETA_SANCIONES[archivo]}/{archivo}", BASE_PAGINA + pagina
    anio = "".join(c for c in archivo if c.isdigit())[:4]
    if fuente == "entidades":
        return f"{BASE_ARCHIVOS}/{carpeta}/{archivo}", BASE_PAGINA + pagina
    return f"{BASE_ARCHIVOS}/{carpeta}/{anio}/{archivo}", BASE_PAGINA + pagina


def describir(ruta, fmt):
    # filas, columnas, huella del encabezado y paginas
    filas = columnas = huella = paginas = ""
    if fmt == "xlsx (zip)":
        from python_calamine import CalamineWorkbook
        wb = CalamineWorkbook.from_path(ruta)
        if len(wb.sheet_names) == 1:
            hoja = wb.get_sheet_by_name(wb.sheet_names[0])
            enc = [str(x).strip().upper() for x in hoja.to_python(nrows=1)[0]]
            filas, columnas = hoja.total_height, len(enc)       # total_height ya excluye el encabezado
            huella = hashlib.md5("|".join(enc).encode()).hexdigest()[:12]
        else:
            columnas = f"{len(wb.sheet_names)} hojas"
    elif fmt == "zip":
        # el padron reducido es un zip con un txt separado por |: se describe el txt de adentro
        import zipfile
        with zipfile.ZipFile(ruta) as zf:
            miembros = zf.infolist()
            paginas = f"{len(miembros)} miembros"
            txt = [m for m in miembros if m.filename.lower().endswith(".txt")]
            if txt:
                with zf.open(txt[0]) as f:
                    enc = f.readline().decode("latin-1").strip().upper().split("|")
                    filas = sum(1 for _ in f)
                columnas = len(enc)
                huella = hashlib.md5("|".join(enc).encode()).hexdigest()[:12]
    elif fmt == "pdf":
        import pymupdf
        paginas = pymupdf.open(ruta).page_count
    elif ruta.endswith(".csv"):
        with open(ruta, "rb") as f:
            lineas = f.read().splitlines()
        enc = lineas[0].decode("utf-8", errors="replace").upper().split("|")
        filas, columnas = len(lineas) - 1, len(enc)
        huella = hashlib.md5("|".join(enc).encode()).hexdigest()[:12]
    return filas, columnas, huella, paginas


def leer_manifest():
    if not os.path.exists(CSV_MANIFEST):
        return {}
    with open(CSV_MANIFEST, encoding="utf-8") as f:
        return {r["ruta"]: r for r in csv.DictReader(f)}


def generar():
    previo = leer_manifest()
    filas_csv = dict(previo)
    nuevos = 0
    for ruta in sorted(glob.glob(os.path.join(BRONZE, "*", "snapshot=*", "*"))):
        rel = os.path.relpath(ruta, RAIZ).replace("\\", "/")
        _, _, fuente, snap, archivo = rel.split("/")
        huella_archivo = sha256(ruta)
        if rel in previo:
            if previo[rel]["sha256"] != huella_archivo:
                sys.exit(f"ERROR: {rel} cambio desde que se registro. Bronze no se modifica.")
            continue
        fmt = formato(ruta)
        filas, columnas, huella, paginas = describir(ruta, fmt)
        url, pagina = url_de(fuente, archivo)
        fecha = dt.datetime.fromtimestamp(os.path.getmtime(ruta)).astimezone().isoformat(timespec="seconds")
        fila = {"fuente": fuente, "snapshot": snap.split("=")[1], "archivo": archivo, "ruta": rel,
                "url_origen": url, "pagina_portal": pagina,
                "url_verificada_en": ("2026-11-12" if fuente == "sunat" else "2026-10-11") if url else "",
                "fecha_descarga": fecha, "bytes": os.path.getsize(ruta), "sha256": huella_archivo,
                "formato": fmt, "filas": filas, "columnas": columnas, "huella_esquema": huella,
                "paginas": paginas, "version_script": VERSION_SCRIPT}
        filas_csv[rel] = fila
        destino = os.path.join(MANIFESTS, fuente, snap, archivo + ".json")
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(fila, f, ensure_ascii=False, indent=2)
        nuevos += 1
    os.makedirs(MANIFESTS, exist_ok=True)
    with open(CSV_MANIFEST, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for rel in sorted(filas_csv):
            w.writerow(filas_csv[rel])
    print(f"archivos nuevos: {nuevos} | total en el manifest: {len(filas_csv)}")


def verificar():
    previo = leer_manifest()
    malos = [r for r, fila in previo.items()
             if not os.path.exists(os.path.join(RAIZ, r)) or sha256(os.path.join(RAIZ, r)) != fila["sha256"]]
    sin_registrar = [os.path.relpath(p, RAIZ).replace("\\", "/")
                     for p in glob.glob(os.path.join(BRONZE, "*", "snapshot=*", "*"))
                     if os.path.relpath(p, RAIZ).replace("\\", "/") not in previo]
    print(f"revisados: {len(previo)} | alterados o faltantes: {len(malos)} | sin registrar: {len(sin_registrar)}")
    for r in malos + sin_registrar:
        print("  ", r)
    if malos:
        sys.exit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] == "verificar":
        verificar()
    else:
        generar()
