# cobertura del dato que ayuda al arranque en frio (fase 3b, ADR-011; fase 4, ADR-012; fase 6, ADR-014).
#
# un proveedor sin historial solo mejora si se conoce su region. hay tres fuentes:
#
#   REMYPE       as-of de verdad, con valid_from por acreditacion (ADR-002). Cubre poco: ~10 %
#   onboarding   lo que el proveedor declara al usar el servicio (fase 4), con la fecha de la declaracion
#   padron SUNAT snapshot del domicilio fiscal, sin vigencias (ADR-014). Es la que sube la cobertura al 70 %
#
# este script mide la cobertura de cada fuente por separado y combinadas, **con el filtro as-of por consulta**
# (valid_from < lunes), que es mas estricto que contar proveedores: una acreditacion posterior al lunes no
# cuenta para esa consulta. El padron no tiene vigencias, asi que cuenta para todas las consultas de un
# proveedor que este en el archivo.
#
# uso: python pipelines/cobertura_frio.py [--rol evaluacion|entrenamiento] [--servicio-db ruta]

import argparse, os, sys

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SILVER = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
GOLD = os.path.join(RAIZ, "data", "gold").replace("\\", "/")
SERVICIO_DB = os.path.join(RAIZ, "data", "servicio", "servicio.duckdb")
PADRON = os.path.join(RAIZ, "data", "gold", "padron", "padron_ruc.parquet")


def cobertura(rol="evaluacion", servicio_db=SERVICIO_DB):
    con = duckdb.connect()
    con.execute("set enable_progress_bar=false")
    con.execute(f"""
        create table frias as
        select actor_id, lunes from read_parquet('{GOLD}/consultas.parquet')
        where con_historial = false and rol = $rol""", {"rol": rol})
    con.execute(f"""
        create table remype as
        select distinct c.actor_id
        from frias c join read_parquet('{SILVER}/remype.parquet') r
            on r.actor_id = c.actor_id and r.valid_from < c.lunes""")
    if os.path.exists(servicio_db):
        # attach de solo lectura: no toca la base del servicio mientras este corriendo
        con.execute(f"attach '{servicio_db.replace(chr(92), '/')}' as s (read_only)")
        con.execute("""create table declarado as
            select distinct o.actor_id from s.onboarding o
            where o.actor_id in (select distinct actor_id from frias)""")
    else:
        con.execute("create table declarado as select actor_id from frias where false")
    if os.path.exists(PADRON):
        con.execute(f"""create table padron as
            select distinct c.actor_id
            from frias c
            join read_parquet('{SILVER}/actores.parquet') a on a.actor_id = c.actor_id
            join read_parquet('{PADRON.replace(chr(92), '/')}') p on p.ruc = a.ruc""")
    else:
        con.execute("create table padron as select actor_id from frias where false")
    total = con.execute("select count(distinct actor_id) from frias").fetchone()[0]
    con_remype = con.execute("select count(*) from remype").fetchone()[0]
    con_declarado = con.execute("select count(*) from declarado").fetchone()[0]
    con_padron = con.execute("select count(*) from padron").fetchone()[0]
    con_alguna = con.execute("""select count(*) from (
        select actor_id from remype union select actor_id from declarado
        union select actor_id from padron)""").fetchone()[0]
    pct = lambda n: round(100 * n / total, 1) if total else 0.0  # noqa: E731
    return {"rol": rol, "proveedores_sin_historial": total,
            "con_remype": con_remype, "con_remype_pct": pct(con_remype),
            "con_onboarding": con_declarado, "con_onboarding_pct": pct(con_declarado),
            "con_padron": con_padron, "con_padron_pct": pct(con_padron),
            "con_alguna": con_alguna, "con_alguna_region_pct": pct(con_alguna)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("--rol", default="evaluacion", choices=["evaluacion", "entrenamiento"])
    a.add_argument("--servicio-db", default=SERVICIO_DB)
    x = a.parse_args()
    r = cobertura(x.rol, x.servicio_db)
    print(f"proveedores sin historial ({r['rol']}): {r['proveedores_sin_historial']}")
    print(f"  con REMYPE anterior al lunes:      {r['con_remype']:>5}  ({r['con_remype_pct']} %)")
    print(f"  con región declarada (onboarding):  {r['con_onboarding']:>5}  ({r['con_onboarding_pct']} %)")
    print(f"  con domicilio fiscal (padrón):     {r['con_padron']:>5}  ({r['con_padron_pct']} %)")
    print(f"  con alguna de las tres:            {r['con_alguna']:>5}  ({r['con_alguna_region_pct']} %)")


if __name__ == "__main__":
    main()
