# Medicion de la fuga por seleccion de la muestra de entrenamiento (dictamen A3).
#
# Reconstruye, de forma determinista y desde silver, dos mundos de la muestra de ENTRENamiento por corte:
#   - con fuga  : el cupo de 200 actores por lunes se llena desde el conjunto activo con TODAS las ofertas
#                 (como el pipeline anterior, que filtraba por corte despues de muestrear).
#   - corregido : el cupo se llena as-of el limite del corte c = inicio_de(corte) (activos_asof), sin mirar ofertas
#                 conocidas despues de c.
# Ambos mundos usan el mismo orden determinista md5(actor|lunes|'e'), el mismo cupo (200) y excluyen a los mismos
# impedidos, asi que la unica diferencia es CUANDO se aplica el limite del corte.
#
# Denominador correcto (dictamen A3): la unidad es la PLAZA actor x lunes (200 x n_lunes), no el proveedor. Se
# reporta el cambio en un sentido (altas/plazas = bajas/plazas) y el simetrico ((altas+bajas)/plazas).
#
# Salida:
#   docs/correccion/fuga_diff_actores.csv   una fila por plaza que cambia, con la clave del actor seudonimizada por
#                                           HMAC-SHA-256 (clave secreta local, no publicada; ver clave_hmac()).
#   imprime la tabla resumen por corte.
#
# Uso:  python pipelines/medicion_fuga.py

import csv
import hashlib
import hmac
import os
import secrets
import sys

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
import protocolo  # noqa: E402

PLATA = os.path.join(RAIZ, "data", "silver", "plata.duckdb")
SALIDA = os.path.join(RAIZ, "docs", "correccion", "fuga_diff_actores.csv")
SECRETO = os.path.join(RAIZ, "data", "secreto_hmac.key")   # local, gitignored, no se publica
CORTES = ["V", "C1", "C2", "C3", "C4", "C5"]
CUPO = protocolo.CONSULTAS_ENTRENAMIENTO   # 200 plazas por lunes


def clave_hmac():
    # clave secreta estable y local (dictamen G4): de la variable de entorno HMAC_KEY o de un archivo gitignored;
    # si no existe, se genera una y se guarda. Nunca se versiona ni se publica.
    env = os.environ.get("HMAC_KEY")
    if env:
        return env.encode()
    if os.path.exists(SECRETO):
        return open(SECRETO, "rb").read()
    k = secrets.token_bytes(32)
    with open(SECRETO, "wb") as f:
        f.write(k)
    return k


def seudo(clave, actor_id):
    return hmac.new(clave, actor_id.encode(), hashlib.sha256).hexdigest()[:16]


def muestra(con, pool_sql, params):
    # top-200 actores del pool, orden determinista md5(actor|t|'e'), sin impedidos
    return {r[0] for r in con.execute(f"""
        select actor_id from (
            select actor_id, row_number() over (order by md5(actor_id || '|' || $t || '|e')) orden
            from ({pool_sql}) where actor_id not in (select actor_id from impedido))
        where orden <= {CUPO}""", params).fetchall()}


def medir():
    # conexion en memoria (escribible, para crear las macros) con plata adjunta en solo-lectura; el search_path
    # resuelve los nombres sin calificar (ofertas, actores, items, sanciones...) contra plata
    con = duckdb.connect()
    con.execute(f"attach '{PLATA.replace(chr(92), '/')}' as plata (read_only)")
    con.execute("set search_path='memory,plata'")
    con.execute(open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8").read())
    con.execute(open(os.path.join(RAIZ, "pipelines", "asof_muestreo.sql"), encoding="utf-8").read())
    clave = clave_hmac()

    resumen, diffs = {}, []
    for corte in CORTES:
        c = protocolo.inicio_de(corte)
        lunes = protocolo.lunes_de_entrenamiento(corte)
        altas = bajas = 0
        for t in lunes:
            con.execute("""create or replace temp table impedido as
                select distinct actor_id from sancionados_asof($t) where $t >= sanciones_verificables_desde()""",
                        {"t": t})
            # pool con fuga: todas las ofertas; pool corregido: solo las conocidas hasta c
            con.execute("""create or replace temp table activos as
                select o.postor_actor_id as actor_id from items_abiertos($t) a join ofertas o using (item_key)
                join actores ac on ac.actor_id = o.postor_actor_id and ac.ruc_valido
                where o.tipo_postor = 'proveedor' group by 1""", {"t": t})
            leaky = muestra(con, "select actor_id from activos", {"t": t})
            corr = muestra(con, "select actor_id from activos_asof($t, $c)", {"t": t, "c": c})
            for a in corr - leaky:
                diffs.append((corte, str(t), seudo(clave, a), "alta")); altas += 1
            for a in leaky - corr:
                diffs.append((corte, str(t), seudo(clave, a), "baja")); bajas += 1
        plazas = CUPO * len(lunes)
        resumen[corte] = {"lunes": len(lunes), "plazas": plazas, "altas": altas, "bajas": bajas,
                          "un_sentido": altas / plazas, "simetrico": (altas + bajas) / plazas}
    con.close()
    return resumen, diffs


def main():
    resumen, diffs = medir()
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["corte", "lunes", "actor_seudonimo", "tipo"])
        w.writerows(diffs)

    print("Cambio de composicion de la muestra de entrenamiento (unidad = plaza actor x lunes)\n")
    print(f"{'Corte':6} {'Plazas':>8} {'Altas':>7} {'Bajas':>7} {'un sentido':>12} {'simetrico':>11}")
    for c in CORTES:
        r = resumen[c]
        print(f"{c:6} {r['plazas']:>8,} {r['altas']:>7} {r['bajas']:>7} "
              f"{r['un_sentido']*100:>11.2f}% {r['simetrico']*100:>10.2f}%")
    print(f"\narchivo de diferencias: {os.path.relpath(SALIDA, RAIZ)} ({len(diffs)} filas)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
