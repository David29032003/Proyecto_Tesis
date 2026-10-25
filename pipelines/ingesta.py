# ingesta: bronze -> staging (parquet con todas las columnas como texto)
#
# uso:
#   python pipelines/ingesta.py                 todas las fuentes
#   python pipelines/ingesta.py pac ofertantes  solo esas fuentes
#   python pipelines/ingesta.py --forzar        rehace todo aunque no haya cambios
#
# por cada archivo de datos del manifest:
#   1. revisa que su sha-256 sea el del manifest (bronze no se toca)
#   2. valida el archivo: tipo real, tamanio, zip sin rutas raras ni compresion exagerada, codificacion
#   3. revisa el encabezado contra el contrato (contracts/sources/<fuente>.yaml): huella, columnas,
#      formato de fechas y numeros. si algo no calza se detiene y dice que fue
#   4. escribe data/staging/<fuente>/snapshot=<fecha>/<archivo>.parquet y al lado un .json con lo que
#      entro y lo que salio
# si el .json ya dice que se proceso el mismo archivo con el mismo contrato y el mismo codigo, lo salta.

import csv, datetime as dt, fnmatch, glob, hashlib, json, os, re, sys, time, zipfile

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRATOS = os.path.join(RAIZ, "contracts", "sources")
MANIFEST = os.path.join(RAIZ, "data", "manifests", "bronze_manifest.csv")
STAGING = os.path.join(RAIZ, "data", "staging")

MAX_BYTES = 1_000_000_000          # ningun archivo de bronze pasa de 400 MB
MAX_DESCOMPRIMIDO = 2_000_000_000  # el pac 2024 descomprimido pesa ~400 MB
MAX_RAZON_ZIP = 50                 # la mayor razon vista en la fase 0 fue 8.9
NOMBRE_SEGURO = re.compile(r"^[\w .()\-]+$")

FORMATOS_FECHA = {
    "iso": re.compile(r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2}:\d{2})?"),
    "dmy": re.compile(r"\d{2}/\d{2}/\d{4}"),
    "dmy2": re.compile(r"\d{2}/\d{2}/\d{2}"),
    "compacta": re.compile(r"\d{8}"),
}
NUMERO = re.compile(r"-?\d+(\.\d+)?([eE][-+]?\d+)?")   # hay montos escritos como '0E-10'


class ErrorContrato(Exception):
    pass


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def sha256_texto(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def huella(encabezado):
    # igual que en bronze_manifest.py: md5 de los nombres en mayusculas
    return hashlib.md5("|".join(str(c).strip().upper() for c in encabezado).encode()).hexdigest()[:12]


def leer_contrato(fuente):
    ruta = os.path.join(CONTRATOS, fuente + ".yaml")
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    c = yaml.safe_load(texto)
    c["sha"] = sha256_texto(texto)[:12]
    # "archivos" puede ser un patron o un diccionario patron -> reglas propias de ese archivo
    if isinstance(c["archivos"], str):
        c["archivos"] = {c["archivos"]: {}}
    for patron, reglas in c["archivos"].items():
        for clave in ("huellas", "renombrar", "columnas", "hojas"):
            reglas.setdefault(clave, c.get(clave))
        reglas["renombrar"] = reglas["renombrar"] or {}
    return c


def reglas_de(contrato, archivo):
    for patron, reglas in contrato["archivos"].items():
        if fnmatch.fnmatch(archivo, patron):
            return reglas
    return None


def a_texto(v):
    # deja cada celda como texto de una sola forma: 471992.0 -> '471992', fecha -> aaaa-mm-dd
    if v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, dt.datetime):
        if v.time() == dt.time(0, 0):
            return v.strftime("%Y-%m-%d")
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, dt.date):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    return s if s else None


# ---------- validacion del archivo (antes de abrirlo) ----------

def validar_archivo(ruta, formato):
    nombre = os.path.basename(ruta)
    if not NOMBRE_SEGURO.match(nombre):
        raise ErrorContrato(f"{nombre}: nombre de archivo con caracteres raros")
    tam = os.path.getsize(ruta)
    if tam == 0 or tam > MAX_BYTES:
        raise ErrorContrato(f"{nombre}: tamanio fuera de rango ({tam} bytes)")
    with open(ruta, "rb") as f:
        inicio = f.read(4)
    if formato == "xlsx":
        if inicio != b"PK\x03\x04":
            raise ErrorContrato(f"{nombre}: dice ser xlsx pero no es un zip")
        with zipfile.ZipFile(ruta) as z:
            entradas = z.infolist()
            if len(entradas) > 1000:
                raise ErrorContrato(f"{nombre}: el zip tiene {len(entradas)} entradas")
            for e in entradas:
                if e.filename.startswith(("/", "\\")) or ".." in e.filename or ":" in e.filename:
                    raise ErrorContrato(f"{nombre}: ruta sospechosa dentro del zip: {e.filename}")
            total = sum(e.file_size for e in entradas)
            if total > MAX_DESCOMPRIMIDO or total / tam > MAX_RAZON_ZIP:
                raise ErrorContrato(f"{nombre}: descomprimido pesaria {total} bytes (razon {total / tam:.1f})")
    elif formato == "pdf":
        if inicio != b"%PDF":
            raise ErrorContrato(f"{nombre}: dice ser pdf pero no lo es")
    elif formato == "csv":
        if inicio[:2] == b"PK" or inicio == b"%PDF":
            raise ErrorContrato(f"{nombre}: dice ser csv pero es binario")


# ---------- lectura por formato ----------

def leer_xlsx(ruta, reglas):
    from python_calamine import CalamineWorkbook
    wb = CalamineWorkbook.from_path(ruta)
    if len(wb.sheet_names) != 1:
        raise ErrorContrato(f"se esperaba una sola hoja y hay {wb.sheet_names}")
    hoja = wb.sheet_names[0]
    if reglas.get("hojas") and hoja not in reglas["hojas"]:
        raise ErrorContrato(f"hoja '{hoja}' no esta en el contrato {reglas['hojas']}")
    filas = wb.get_sheet_by_name(hoja).to_python()
    encabezado = [str(x).strip() for x in filas[0]]
    datos = [[a_texto(v) for v in fila] for fila in filas[1:]]
    return hoja, encabezado, datos


def leer_csv(ruta, contrato):
    with open(ruta, "rb") as f:
        crudo = f.read()
    try:
        texto = crudo.decode(contrato["codificacion"])   # estricto: falla si hay bytes que no existen
    except UnicodeDecodeError as e:
        raise ErrorContrato(f"no se puede leer como {contrato['codificacion']}: byte {e.start}")
    lector = csv.reader(texto.splitlines(), delimiter=contrato["separador"])
    filas = list(lector)
    encabezado = [c.strip() for c in filas[0]]
    datos = [[a_texto(v) for v in fila] for fila in filas[1:]]
    return None, encabezado, datos


ES_RUC = re.compile(r"^(10|15|17|20)\d{9}$")
ES_FECHA = re.compile(r"^(\d{2})/(\d{2})/(\d{2}|\d{4})$")
FECHA_PEGADA = re.compile(r"^(.*\S)\s+(\d{2}/\d{2}/(?:\d{2}|\d{4}))$")   # 'CORONEL GREGORIO ALBARRACIN LANC 28/11/2012'
RUC_PEGADO = re.compile(r"^(.*\S)\s+((?:10|15|17|20)\d{9})$")             # razon social larga con el ruc al final
ES_COND = re.compile(r"^(MICRO|PEQUEÑA)( EMPRESA)?$")
ES_NUMERO_REG = re.compile(r"^\d{1,3}(,\d{3})+$|^\d{1,6}$")   # n.o de registro: 278911 o 37,149
ENCABEZADO_REMYPE = {
    "RAZON SOCIAL", "NUMERO DE", "RUC", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "FECHA DE", "SOLICITUD",
    "ACREDITACION", "CONDICION", "ACREDITACIÓN", "Nº DE RUC", "RAZÓN SOCIAL", "UBICACIÓN DE LA EMPRESA",
    "PRESENTACIÓN DE", "LA SOLICITUD", "CONDICIÓN", "REGISTRO NACIONAL DE LA MICRO Y PEQUEÑA EMPRESA - REMYPE",
    "Relación de Empresas Acreditadas de enero a diciembre 2017",
}


def fecha_remype(s):
    d, m, a = ES_FECHA.match(s).groups()
    if len(a) == 2:
        a = "20" + a                     # todas las acreditaciones son de 2008 a 2017
    return f"{a}-{m}-{d}"


def leer_remype(ruta, reglas):
    # el pdf es una tabla de excel; el texto sale celda por celda en orden de lectura
    import pymupdf
    doc = pymupdf.open(ruta)
    if doc.page_count != reglas["paginas"]:
        raise ErrorContrato(f"se esperaban {reglas['paginas']} paginas y hay {doc.page_count}")
    paginas = [p.get_text().split("\n") for p in doc]
    return parsear_remype(paginas, reglas["orden"])


def parsear_remype(paginas, orden):
    # paginas: lista con las lineas de texto de cada pagina
    lineas = []
    for n, pagina in enumerate(paginas, start=1):
        texto = [l.strip() for l in pagina if l.strip()]
        i = 0
        while i < len(texto) and texto[i] in ENCABEZADO_REMYPE:   # encabezado al inicio de cada pagina
            i += 1
        for l in texto[i:]:
            # celdas largas que el pdf junta en una sola linea
            m = FECHA_PEGADA.match(l) or RUC_PEGADO.match(l)
            if m:
                lineas += [(n, m.group(1)), (n, m.group(2))]
            else:
                lineas.append((n, l))
    datos, numeros = [], []
    for i, (pag, l) in enumerate(lineas):
        if not ES_RUC.match(l):
            continue
        # n.o de registro: justo antes del ruc (2017) o antes de la razon social (2008-2016)
        for k in range(i - 1, max(i - 5, -1), -1):
            if ES_NUMERO_REG.match(lineas[k][1]):
                numeros.append(int(lineas[k][1].replace(",", "")))
                break
        ubic, antes, despues, cond, j = [], [], [], None, i + 1
        while j < len(lineas) and j - i < 14 and not (len(antes) + len(despues) == 2 and cond):
            s = lineas[j][1]
            if ES_RUC.match(s):
                break
            if ES_FECHA.match(s):
                (despues if cond else antes).append(fecha_remype(s))
            elif ES_COND.match(s):
                cond = s.split()[0]
            elif not antes and not cond:
                ubic.append(s)
            j += 1
        if orden == "ruc_antes_de_razon":
            ubic = ubic[-3:]                  # antes de la ubicacion viene la razon social
            # orden: solicitud, condicion, acreditacion (la solicitud a veces viene vacia)
            solicitud = antes[0] if antes else None
            acreditacion = despues[0] if despues else None
        else:
            ubic = ubic[:3]
            # orden: solicitud, acreditacion, condicion
            solicitud = antes[0] if len(antes) == 2 else None
            acreditacion = antes[1] if len(antes) == 2 else None
        ubic += [None] * (3 - len(ubic))
        datos.append([l, ubic[0], ubic[1], ubic[2], solicitud, acreditacion, cond, str(pag)])
    numeros = max(numeros)
    encabezado = ["RUC", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "FECHA_SOLICITUD", "FECHA_ACREDITACION",
                  "CONDICION", "PAGINA"]
    return numeros, encabezado, datos


# ---------- reglas del contrato ----------

def revisar_encabezado(encabezado, reglas, huella_manifest):
    h = huella(encabezado)
    if h not in (reglas["huellas"] or {}):
        raise ErrorContrato(f"huella de esquema nueva {h}. columnas: {encabezado}")
    if huella_manifest and h != huella_manifest:
        raise ErrorContrato(f"la huella {h} no coincide con la del manifest {huella_manifest}")
    columnas = [reglas["renombrar"].get(c.upper(), c.upper()) for c in encabezado]
    if columnas != reglas["columnas"]:
        faltan = [c for c in reglas["columnas"] if c not in columnas]
        sobran = [c for c in columnas if c not in reglas["columnas"]]
        raise ErrorContrato(f"columnas distintas al contrato. faltan: {faltan} sobran: {sobran}")
    return h, columnas


def revisar_valores(columnas, datos, contrato):
    ancho = len(columnas)
    for k, fila in enumerate(datos):
        if len(fila) > ancho:
            if any(v is not None for v in fila[ancho:]):
                raise ErrorContrato(f"la fila {k + 2} tiene mas celdas que el encabezado")
            del fila[ancho:]
        elif len(fila) < ancho:
            fila += [None] * (ancho - len(fila))
    problemas = []
    for col, formatos in (contrato.get("fechas") or {}).items():
        if col not in columnas:
            continue
        j = columnas.index(col)
        malos = [f[j] for f in datos if f[j] is not None
                 and not any(FORMATOS_FECHA[x].fullmatch(f[j]) for x in formatos)]
        if malos:
            problemas.append(f"{col}: {len(malos)} valores fuera de {formatos}, por ejemplo {malos[:5]}")
    for col in contrato.get("numeros") or []:
        if col not in columnas:
            continue
        j = columnas.index(col)
        malos = [f[j] for f in datos if f[j] is not None and not NUMERO.fullmatch(f[j])]
        if malos:
            problemas.append(f"{col}: {len(malos)} valores que no son numeros, por ejemplo {malos[:5]}")
    excepciones = contrato.get("excepciones") or {}
    for col, patron in (contrato.get("codigos") or {}).items():
        if col not in columnas:
            continue
        j, regex = columnas.index(col), re.compile(patron)
        conocidos = set(excepciones.get(col, []))
        malos = [f[j] for f in datos if f[j] is not None and not regex.fullmatch(f[j]) and f[j] not in conocidos]
        if malos:
            problemas.append(f"{col}: {len(malos)} codigos fuera del patron {patron}, por ejemplo {malos[:5]}")
    if problemas:
        raise ErrorContrato("; ".join(problemas))


def escribir_parquet(columnas, datos, archivo, snapshot, destino):
    tabla = {c: pa.array([f[j] for f in datos], type=pa.string()) for j, c in enumerate(columnas)}
    tabla["_archivo"] = pa.array([archivo] * len(datos), type=pa.string())
    tabla["_snapshot"] = pa.array([snapshot] * len(datos), type=pa.string())
    tabla["_fila"] = pa.array(range(2, len(datos) + 2), type=pa.int32())   # fila en el excel
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    temporal = destino + ".tmp"
    pq.write_table(pa.table(tabla), temporal, compression="zstd")
    os.replace(temporal, destino)


# ---------- un archivo ----------

def ingerir(fila, contrato, version_codigo, forzar):
    archivo, snapshot, fuente = fila["archivo"], fila["snapshot"], fila["fuente"]
    reglas = reglas_de(contrato, archivo)
    ruta = os.path.join(RAIZ, fila["ruta"])
    destino = os.path.join(STAGING, fuente, f"snapshot={snapshot}", archivo + ".parquet")
    registro = destino + ".json"

    if sha256(ruta) != fila["sha256"]:
        raise ErrorContrato(f"{fila['ruta']} cambio desde que se registro en el manifest")
    if not forzar and os.path.exists(registro) and os.path.exists(destino):
        with open(registro, encoding="utf-8") as f:
            previo = json.load(f)
        if (previo["sha256_bronze"] == fila["sha256"] and previo["contrato_sha"] == contrato["sha"]
                and previo["codigo_sha"] == version_codigo and previo["sha256_parquet"] == sha256(destino)):
            return "sin cambios", previo["filas"]

    validar_archivo(ruta, contrato["formato"])
    extra = {}
    if contrato["formato"] == "xlsx":
        hoja, encabezado, datos = leer_xlsx(ruta, reglas)
        h, columnas = revisar_encabezado(encabezado, reglas, fila["huella_esquema"])
    elif contrato["formato"] == "csv":
        hoja, encabezado, datos = leer_csv(ruta, contrato)
        h, columnas = revisar_encabezado(encabezado, reglas, fila["huella_esquema"])
    else:
        numerados, columnas, datos = leer_remype(ruta, reglas)
        hoja, h = None, None
        perdidos = (numerados - len(datos)) / numerados
        incompletos = sum(1 for d in datos if d[5] is None or d[6] is None)   # sin acreditacion o condicion
        fuera = sum(1 for d in datos if d[5] and not reglas["acreditacion_desde"] <= d[5] <= reglas["acreditacion_hasta"])
        extra = {"registros_numerados": numerados, "registros_perdidos": numerados - len(datos),
                 "registros_incompletos": incompletos, "acreditacion_fuera_de_rango": fuera}
        if perdidos > contrato["max_registros_perdidos"]:
            raise ErrorContrato(f"se leyeron {len(datos)} de {numerados} registros numerados")
        if incompletos / len(datos) > contrato["max_registros_perdidos"]:
            raise ErrorContrato(f"{incompletos} registros sin fecha de acreditacion o sin condicion")
        if fuera:
            raise ErrorContrato(f"{fuera} fechas de acreditacion fuera del rango del archivo")

    revisar_valores(columnas, datos, contrato)
    if fila["filas"] and int(fila["filas"]) != len(datos):
        raise ErrorContrato(f"el manifest dice {fila['filas']} filas y se leyeron {len(datos)}")

    escribir_parquet(columnas, datos, archivo, snapshot, destino)
    salida = {"fuente": fuente, "snapshot": snapshot, "archivo": archivo, "ruta_bronze": fila["ruta"],
              "sha256_bronze": fila["sha256"], "hoja": hoja, "huella": h, "filas": len(datos),
              "columnas": columnas, "contrato_sha": contrato["sha"], "codigo_sha": version_codigo,
              "pyarrow": pa.__version__, "sha256_parquet": sha256(destino), **extra}
    with open(registro, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    return "escrito", len(datos)


def leer_manifest():
    with open(MANIFEST, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main(args):
    forzar = "--forzar" in args
    pedidas = [a for a in args if not a.startswith("--")]
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        version_codigo = sha256_texto(f.read())[:12]
    manifest = leer_manifest()

    # si hay archivos en bronze que no estan en el manifest, primero hay que registrarlos
    registrados = {r["ruta"] for r in manifest}
    sueltos = [os.path.relpath(p, RAIZ).replace("\\", "/")
               for p in glob.glob(os.path.join(RAIZ, "data", "bronze", "*", "snapshot=*", "*"))]
    sueltos = [p for p in sueltos if p not in registrados]
    if sueltos:
        sys.exit(f"ERROR: hay archivos en bronze sin registrar, correr antes pipelines/bronze_manifest.py: {sueltos}")

    fuentes = sorted({os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(CONTRATOS, "*.yaml"))})
    if pedidas:
        desconocidas = [f for f in pedidas if f not in fuentes]
        if desconocidas:
            sys.exit(f"ERROR: fuentes sin contrato: {desconocidas}")
        fuentes = pedidas

    corrida = {"inicio": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "codigo_sha": version_codigo, "archivos": []}
    errores = 0
    for fuente in fuentes:
        contrato = leer_contrato(fuente)
        filas = [r for r in manifest if r["fuente"] == fuente and reglas_de(contrato, r["archivo"]) is not None]
        if not filas:
            print(f"{fuente}: no hay archivos en el manifest")
            continue
        for fila in filas:
            t = time.time()
            try:
                estado, n = ingerir(fila, contrato, version_codigo, forzar)
            except ErrorContrato as e:
                estado, n = "ERROR: " + str(e), 0
                errores += 1
            seg = time.time() - t
            print(f"{fuente:15s} {fila['snapshot']} {fila['archivo']:40s} {n:>9,} filas  {seg:5.1f} s  {estado}")
            corrida["archivos"].append({"fuente": fuente, "snapshot": fila["snapshot"], "archivo": fila["archivo"],
                                        "estado": estado, "filas": n, "segundos": round(seg, 1)})
    corrida["fin"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    corrida["errores"] = errores
    carpeta = os.path.join(STAGING, "_corridas")
    os.makedirs(carpeta, exist_ok=True)
    nombre = "ingesta_" + corrida["inicio"][:19].replace(":", "").replace("-", "") + ".json"
    with open(os.path.join(carpeta, nombre), "w", encoding="utf-8") as f:
        json.dump(corrida, f, ensure_ascii=False, indent=2)
    if errores:
        sys.exit(f"ERROR: {errores} archivos no pasaron el contrato (detalle arriba)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
