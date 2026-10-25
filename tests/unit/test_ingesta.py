# pruebas de la ingesta con archivos chicos hechos a mano (no tocan data/bronze)
import datetime as dt, hashlib, json, os, zipfile

import pyarrow.parquet as pq
import pytest

import ingesta
from ingesta import ErrorContrato


def test_a_texto():
    assert ingesta.a_texto(471992.0) == "471992"
    assert ingesta.a_texto(0.5) == "0.5"
    assert ingesta.a_texto(dt.datetime(2026, 1, 12, 13, 59)) == "2026-01-12 13:59:00"
    assert ingesta.a_texto(dt.datetime(2026, 1, 12)) == "2026-01-12"
    assert ingesta.a_texto(dt.date(2019, 11, 7)) == "2019-11-07"
    assert ingesta.a_texto("  hola ") == "hola"
    assert ingesta.a_texto("") is None
    assert ingesta.a_texto(None) is None


def test_numeros():
    for v in ["1", "1.0000000000", "-3.5", "0E-10"]:
        assert ingesta.NUMERO.fullmatch(v)
    for v in ["abc", "1,5", ""]:
        assert not ingesta.NUMERO.fullmatch(v)


def test_huella_igual_que_el_manifest():
    # misma huella con mayusculas o minusculas, distinta si cambia una columna
    assert ingesta.huella(["ruc", "nombre"]) == ingesta.huella(["RUC", "NOMBRE"])
    assert ingesta.huella(["RUC", "NOMBRE"]) != ingesta.huella(["RUC", "NOMBRE", "NUEVA"])
    assert ingesta.huella(["RUC", "NOMBRE"]) == hashlib.md5(b"RUC|NOMBRE").hexdigest()[:12]


def test_renombrar_y_columnas():
    reglas = ingesta.leer_contrato("proveedores")["archivos"]["CONOSCE_PROVEEDORES*_0.xlsx"]
    enc_2018 = ["RUC PROVEEDOR", "PROVEEDOR", "ORIGEN", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "REGISTRO",
                "D_FEC_INICIOVIGENCIA", "D_FEC_FINVIGENCIA"]
    enc_2020 = ["COL_1"] + enc_2018[1:]
    _, c1 = ingesta.revisar_encabezado([c.lower() for c in enc_2018], reglas, "")
    _, c2 = ingesta.revisar_encabezado(enc_2020, reglas, "")
    assert c1 == c2 and c1[0] == "RUC_PROVEEDOR"
    with pytest.raises(ErrorContrato, match="huella de esquema nueva"):
        ingesta.revisar_encabezado(enc_2020 + ["COLUMNA_NUEVA"], reglas, "")
    with pytest.raises(ErrorContrato, match="no coincide con la del manifest"):
        ingesta.revisar_encabezado(enc_2020, reglas, "000000000000")


def test_valores_fuera_de_contrato():
    contrato = {"fechas": {"F": ["dmy"]}, "numeros": ["M"], "codigos": {"RUC": r"\d{11}"},
                "excepciones": {"RUC": ["ESVICSAC"]}}
    cols = ["F", "M", "RUC"]
    ingesta.revisar_valores(cols, [["01/02/2026", "0E-10", "20131369043"], [None, None, "ESVICSAC"]], contrato)
    with pytest.raises(ErrorContrato, match="F: 1 valores"):
        ingesta.revisar_valores(cols, [["2026-02-01", "1", "20131369043"]], contrato)
    with pytest.raises(ErrorContrato, match="M: 1 valores"):
        ingesta.revisar_valores(cols, [["01/02/2026", "mil", "20131369043"]], contrato)
    with pytest.raises(ErrorContrato, match="RUC: 1 codigos"):
        ingesta.revisar_valores(cols, [["01/02/2026", "1", "OTRANOMBRE"]], contrato)
    with pytest.raises(ErrorContrato, match="mas celdas"):
        ingesta.revisar_valores(cols, [["01/02/2026", "1", "20131369043", "extra"]], contrato)


def test_validar_archivo(tmp_path):
    # zip con una ruta que sale de la carpeta
    malo = tmp_path / "malo.xlsx"
    with zipfile.ZipFile(malo, "w") as z:
        z.writestr("../fuera.txt", "x")
    with pytest.raises(ErrorContrato, match="ruta sospechosa"):
        ingesta.validar_archivo(str(malo), "xlsx")
    # texto con extension de excel
    falso = tmp_path / "falso.xlsx"
    falso.write_text("RUC|NOMBRE\n")
    with pytest.raises(ErrorContrato, match="no es un zip"):
        ingesta.validar_archivo(str(falso), "xlsx")
    # pdf con extension csv
    pdf = tmp_path / "datos.csv"
    pdf.write_bytes(b"%PDF-1.5 ...")
    with pytest.raises(ErrorContrato, match="binario"):
        ingesta.validar_archivo(str(pdf), "csv")
    # nombre con caracteres raros
    raro = tmp_path / "a;b.csv"
    raro.write_text("x")
    with pytest.raises(ErrorContrato, match="nombre"):
        ingesta.validar_archivo(str(raro), "csv")


def test_parsear_remype_2008_2016():
    pagina = ["RAZON SOCIAL", "NUMERO DE ", "RUC", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "FECHA DE ",
              "SOLICITUD", "FECHA DE ", "ACREDITACION", "CONDICION",
              "1", "- - -", "10100579991", "APURIMAC", "ANDAHUAYLAS", "TALAVERA", "01/10/2012", "09/10/2012",
              "MICRO EMPRESA",
              "2", "RAZON SOCIAL MUY LARGA - RAZON S 20532624810", "TACNA", "TACNA",
              "CORONEL GREGORIO ALBARRACIN LANC 28/11/2012", "07/12/2012", "PEQUEÑA EMPRESA"]
    n, _, datos = ingesta.parsear_remype([pagina], "razon_antes_del_ruc")
    assert n == 2 and len(datos) == 2
    assert datos[0] == ["10100579991", "APURIMAC", "ANDAHUAYLAS", "TALAVERA", "2012-10-01", "2012-10-09", "MICRO", "1"]
    assert datos[1] == ["20532624810", "TACNA", "TACNA", "CORONEL GREGORIO ALBARRACIN LANC", "2012-11-28",
                        "2012-12-07", "PEQUEÑA", "1"]


def test_parsear_remype_2017():
    pagina = ["REGISTRO NACIONAL DE LA MICRO Y PEQUEÑA EMPRESA - REMYPE", "DEPARTAMENTO", "PROVINCIA", "DISTRITO",
              "1", "20601790468", "+VISION CARE E.I.R.L.", "LIMA", "LIMA", "MIRAFLORES", "28/08/17", "MICRO", "04/09/17",
              "33,872", "20602159648", "TELIUS S.A.C.", "LIMA", "LIMA", "VILLA EL SALVADOR", "MICRO", "07/12/17"]
    n, _, datos = ingesta.parsear_remype([pagina], "ruc_antes_de_razon")
    assert n == 33872
    assert datos[0][4:7] == ["2017-08-28", "2017-09-04", "MICRO"]
    # sin fecha de solicitud: la unica fecha va despues de la condicion y es la acreditacion
    assert datos[1][1:7] == ["LIMA", "LIMA", "VILLA EL SALVADOR", None, "2017-12-07", "MICRO"]


ENCABEZADO = "RUC|NOMBRE_DE_ENTIDAD|DEPARTAMENTO|PROVINCIA|DISTRITO|CODIGO_SIAF|CODCONSUCODE|ESTADO|ULTIMAACTUALIZACION"


def preparar(tmp_path, monkeypatch, filas, encabezado=ENCABEZADO):
    # arma un bronze de juguete con un csv de entidades y la fila del manifest que le corresponde
    monkeypatch.setattr(ingesta, "RAIZ", str(tmp_path))
    monkeypatch.setattr(ingesta, "STAGING", str(tmp_path / "data" / "staging"))
    carpeta = tmp_path / "data" / "bronze" / "entidades" / "snapshot=2026-01-01"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "entidades_contratantes.csv"
    ruta.write_bytes(("\r\n".join([encabezado] + filas) + "\r\n").encode("cp1252"))
    fila = {"fuente": "entidades", "snapshot": "2026-01-01", "archivo": "entidades_contratantes.csv",
            "ruta": "data/bronze/entidades/snapshot=2026-01-01/entidades_contratantes.csv",
            "sha256": ingesta.sha256(str(ruta)), "huella_esquema": ingesta.huella(encabezado.split("|")),
            "filas": str(len(filas))}
    return ruta, fila


FILAS = ["20290898685|ACADEMIA DE LA MAGISTRATURA|LIMA|LIMA|JESUS MARIA|0014|1940|Activo|17/07/13",
         "*|BENEFICENCIA DE JUMBILLA - BONGARÁ|AMAZONAS|BONGARA|JUMBILLA||2218|Inactivo|17/07/13"]


def test_ingesta_idempotente(tmp_path, monkeypatch):
    ruta, fila = preparar(tmp_path, monkeypatch, FILAS)
    contrato = ingesta.leer_contrato("entidades")
    assert ingesta.ingerir(fila, contrato, "v1", False) == ("escrito", 2)
    destino = tmp_path / "data/staging/entidades/snapshot=2026-01-01/entidades_contratantes.csv.parquet"
    tabla = pq.read_table(destino).to_pylist()
    assert tabla[1]["NOMBRE_DE_ENTIDAD"] == "BENEFICENCIA DE JUMBILLA - BONGARÁ"
    assert tabla[1]["CODIGO_SIAF"] is None and tabla[1]["_fila"] == 3
    primero = json.loads((destino.parent / (destino.name + ".json")).read_text(encoding="utf-8"))
    # misma entrada: no rehace nada
    assert ingesta.ingerir(fila, contrato, "v1", False) == ("sin cambios", 2)
    # otra version del codigo o forzado: rehace y da los mismos bytes
    assert ingesta.ingerir(fila, contrato, "v2", False) == ("escrito", 2)
    assert ingesta.ingerir(fila, contrato, "v2", True) == ("escrito", 2)
    assert ingesta.sha256(str(destino)) == primero["sha256_parquet"]


def test_ingesta_detecta_bronze_alterado(tmp_path, monkeypatch):
    ruta, fila = preparar(tmp_path, monkeypatch, FILAS)
    datos = bytearray(ruta.read_bytes())
    datos[-5] = ord("9")                       # cambia un byte
    ruta.write_bytes(bytes(datos))
    with pytest.raises(ErrorContrato, match="cambio desde que se registro"):
        ingesta.ingerir(fila, ingesta.leer_contrato("entidades"), "v1", False)


def test_ingesta_falla_con_columna_nueva(tmp_path, monkeypatch):
    _, fila = preparar(tmp_path, monkeypatch, [f + "|x" for f in FILAS], ENCABEZADO + "|NUEVA")
    with pytest.raises(ErrorContrato, match="huella de esquema nueva"):
        ingesta.ingerir(fila, ingesta.leer_contrato("entidades"), "v1", False)


def test_ingesta_falla_con_fecha_en_otro_formato(tmp_path, monkeypatch):
    _, fila = preparar(tmp_path, monkeypatch, [FILAS[0].replace("17/07/13", "2013-07-17")])
    with pytest.raises(ErrorContrato, match="ULTIMAACTUALIZACION"):
        ingesta.ingerir(fila, ingesta.leer_contrato("entidades"), "v1", False)


def test_ingesta_falla_con_codificacion_rara(tmp_path, monkeypatch):
    ruta, fila = preparar(tmp_path, monkeypatch, FILAS)
    ruta.write_bytes(ruta.read_bytes().replace(b"JESUS", b"JES\x81S"))   # 0x81 no existe en cp1252
    fila["sha256"] = ingesta.sha256(str(ruta))
    with pytest.raises(ErrorContrato, match="cp1252"):
        ingesta.ingerir(fila, ingesta.leer_contrato("entidades"), "v1", False)
