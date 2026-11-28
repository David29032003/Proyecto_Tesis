# padron reducido del RUC (SUNAT) -> departamento de domicilio fiscal por RUC (ADR-014)
#
# uso: python pipelines/padron_sunat.py            extrae el parquet y corre la validacion
#      python pipelines/padron_sunat.py --valida   solo la validacion, sobre el parquet que ya existe
#
# el arranque en frio necesita la region del proveedor (fase 3b). el REMYPE la trae as-of pero solo cubre el 8 %
# de las consultas sin historial. el padron reducido es publico, gratuito y cubre a todo RUC con domicilio
# fiscal declarado, sin API key.
#
# entrada:  data/bronze/sunat/snapshot=<fecha>/padron_reducido_ruc.zip   (registrado en el manifest)
# salida:   data/gold/padron/padron_ruc.parquet  +  meta.json con sha256   (igual que data/gold/texto/)
#
# el ubigeo son 6 digitos y los 2 primeros identifican el departamento. el campo DEPARTAMENTO del archivo NO
# trae el departamento: trae numero de puerta, asi que no se usa.
#
# LIMITACION TEMPORAL: el padron es un snapshot del dia de descarga, no una tabla con vigencias, asi que no se
# puede aplicar as-of como el REMYPE. Se carga con valid_from = 2000-01-01 y la validacion de abajo mide cuanto
# cuesta ese supuesto: compara el departamento del padron con el del REMYPE, que si tiene fecha.

import argparse, json, os, sys, time, zipfile

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
from plata import sha256  # noqa: E402

SILVER = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
GOLD = os.path.join(RAIZ, "data", "gold").replace("\\", "/")
BRONZE = os.path.join(RAIZ, "data", "bronze", "sunat")
SALIDA = os.path.join(RAIZ, "data", "gold", "padron")
PARQUET = os.path.join(SALIDA, "padron_ruc.parquet")

COL_RUC, COL_UBIGEO = 0, 4

# el padron es un snapshot sin vigencias, asi que entra con una fecha anterior a todos los cortes: de lo
# contrario el filtro as-of lo dejaria fuera en unos cortes y dentro en otros. El costo del supuesto lo mide
# validar(): el departamento del padron coincide con el del REMYPE, que si tiene fecha, y la coincidencia no
# se degrada con la antiguedad de la acreditacion.
VALID_FROM = "2000-01-01"

UBIGEO_DEPTO = {
    "01": "AMAZONAS", "02": "ANCASH", "03": "APURIMAC", "04": "AREQUIPA",
    "05": "AYACUCHO", "06": "CAJAMARCA", "07": "CALLAO", "08": "CUSCO",
    "09": "HUANCAVELICA", "10": "HUANUCO", "11": "ICA", "12": "JUNIN",
    "13": "LA LIBERTAD", "14": "LAMBAYEQUE", "15": "LIMA", "16": "LORETO",
    "17": "MADRE DE DIOS", "18": "MOQUEGUA", "19": "PASCO", "20": "PIURA",
    "21": "PUNO", "22": "SAN MARTIN", "23": "TACNA", "24": "TUMBES",
    "25": "UCAYALI",
}


def zip_del_snapshot():
    # el snapshot mas reciente que haya en bronze
    snaps = sorted(d for d in os.listdir(BRONZE) if d.startswith("snapshot="))
    if not snaps:
        sys.exit(f"ERROR: no hay snapshot de sunat en {BRONZE}")
    snap = snaps[-1]
    return os.path.join(BRONZE, snap, "padron_reducido_ruc.zip"), snap.split("=")[1]


def extraer():
    ruta, snapshot = zip_del_snapshot()
    t0 = time.time()
    print(f"leyendo {os.path.relpath(ruta, RAIZ)} (snapshot {snapshot})")
    rucs, deptos = [], []
    sin_ubigeo = 0
    with zipfile.ZipFile(ruta) as zf:
        txt = [n for n in zf.namelist() if n.lower().endswith(".txt")][0]
        with zf.open(txt) as f:
            f.readline()                                   # encabezado
            for linea in f:
                c = linea.decode("latin-1", errors="replace").split("|")
                if len(c) <= COL_UBIGEO:
                    continue
                ruc, ubigeo = c[COL_RUC].strip(), c[COL_UBIGEO].strip()
                if len(ruc) != 11:
                    continue
                depto = UBIGEO_DEPTO.get(ubigeo[:2]) if len(ubigeo) >= 2 else None
                if depto is None:
                    sin_ubigeo += 1
                    continue
                rucs.append(ruc)
                deptos.append(depto)

    os.makedirs(SALIDA, exist_ok=True)
    pq.write_table(pa.table({"ruc": pa.array(rucs, pa.string()),
                             "departamento": pa.array(deptos, pa.string())}),
                   PARQUET, compression="zstd")
    meta = {"snapshot": snapshot, "zip_sha256": sha256(ruta),
            "rucs_con_departamento": len(rucs), "rucs_sin_ubigeo": sin_ubigeo,
            "departamentos": len(set(deptos)), "sha256": {"padron_ruc.parquet": sha256(PARQUET)},
            "segundos": round(time.time() - t0, 1)}
    with open(os.path.join(SALIDA, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"  con departamento: {len(rucs):,} | sin ubigeo: {sin_ubigeo:,} | {time.time() - t0:.0f} s")
    return meta


def validar():
    # cuanto cuesta usar un snapshot de hoy como si valiera desde siempre. el REMYPE si tiene fecha de
    # acreditacion, asi que sirve de control: si el departamento no se mueve, las dos fuentes coinciden y la
    # coincidencia no se degrada con la antiguedad de la acreditacion.
    con = duckdb.connect()
    con.execute("set enable_progress_bar=false")
    rm = f"""select actor_id, arg_max(departamento, valid_from) as depto, max(valid_from) as fecha
             from read_parquet('{SILVER}/remype.parquet') where departamento is not null group by 1"""
    total = con.execute(f"""
        select count(*), sum((rm.depto = p.departamento)::integer)
        from ({rm}) rm
        join read_parquet('{SILVER}/actores.parquet') a on a.actor_id = rm.actor_id
        join read_parquet('{PARQUET.replace(chr(92), '/')}') p on p.ruc = a.ruc""").fetchone()
    por_anio = con.execute(f"""
        select year(rm.fecha) as anio, count(*) as n,
               round(100.0 * sum((rm.depto = p.departamento)::integer) / count(*), 1) as pct
        from ({rm}) rm
        join read_parquet('{SILVER}/actores.parquet') a on a.actor_id = rm.actor_id
        join read_parquet('{PARQUET.replace(chr(92), '/')}') p on p.ruc = a.ruc
        group by 1 order by 1""").fetchall()
    # mismo universo que pipelines/cobertura_frio.py --rol evaluacion, para que los dos numeros coincidan.
    # ahi esta la version completa, con el filtro as-of por consulta y el onboarding como tercera fuente
    cobertura = con.execute(f"""
        with frias as (select distinct actor_id from read_parquet('{GOLD}/consultas.parquet')
                       where con_historial = false and rol = 'evaluacion')
        select count(distinct f.actor_id),
               count(distinct case when p.ruc is not null then f.actor_id end),
               count(distinct case when r.actor_id is not null then f.actor_id end),
               count(distinct case when p.ruc is not null or r.actor_id is not null then f.actor_id end)
        from frias f
        join read_parquet('{SILVER}/actores.parquet') a on a.actor_id = f.actor_id
        left join read_parquet('{PARQUET.replace(chr(92), '/')}') p on p.ruc = a.ruc
        left join read_parquet('{SILVER}/remype.parquet') r on r.actor_id = f.actor_id""").fetchone()

    n, iguales = total
    res = {"coincidencia_remype": {"n": n, "iguales": int(iguales), "pct": round(100 * iguales / n, 1),
                                   "por_anio_acreditacion": [{"anio": a, "n": m, "pct_igual": p}
                                                             for a, m, p in por_anio]},
           "cobertura_consultas_frias": {"proveedores": cobertura[0], "solo_sunat": cobertura[1],
                                         "solo_remype": cobertura[2], "cualquiera": cobertura[3],
                                         "pct_sunat": round(100 * cobertura[1] / cobertura[0], 1),
                                         "pct_remype": round(100 * cobertura[2] / cobertura[0], 1),
                                         "pct_cualquiera": round(100 * cobertura[3] / cobertura[0], 1)}}
    print(f"\nvalidacion del supuesto temporal (departamento REMYPE as-of vs padron de hoy)")
    print(f"  actores en las dos fuentes: {n:,} | coinciden: {iguales:,} ({res['coincidencia_remype']['pct']}%)")
    print(f"  por anio de acreditacion: " + ", ".join(f"{a}:{p}%" for a, _, p in por_anio))
    c = res["cobertura_consultas_frias"]
    print(f"\ncobertura de la region en proveedores sin historial ({c['proveedores']:,})")
    print(f"  padron SUNAT: {c['solo_sunat']:,} ({c['pct_sunat']}%)")
    print(f"  REMYPE:       {c['solo_remype']:,} ({c['pct_remype']}%)")
    print(f"  cualquiera:   {c['cualquiera']:,} ({c['pct_cualquiera']}%)")

    ruta_meta = os.path.join(SALIDA, "meta.json")
    meta = json.load(open(ruta_meta, encoding="utf-8")) if os.path.exists(ruta_meta) else {}
    meta["validacion"] = res
    with open(ruta_meta, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("--valida", action="store_true", help="solo la validacion, sin volver a extraer")
    x = a.parse_args()
    if not x.valida:
        extraer()
    validar()
