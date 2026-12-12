# capa oro: plata -> data/gold
#
# uso: python pipelines/oro.py
#
# arma las tablas de oro del informe (seccion 7.1) para el producto B. el contrato de cada tabla esta en
# contracts/gold/_gold.yml y se valida con pandera (pipelines/contratos.py).
#
#   candidatos         un item candidato en un lunes (gold_candidate_sets), sale de items_abiertos(t)
#   interacciones      un actor x item x nivel (gold_interactions), con la regla de atribucion v1 y v2 (ADR-005)
#   items_versionados  una version visible de una oportunidad, convocatoria o PAC (gold_items_versioned, ADR-003)
#   consultas          una consulta (proveedor, lunes) de evaluacion o de entrenamiento (ADR-010)
#   elegibilidad       cada regla de rules/v1.yaml para el proveedor de cada consulta (gold_eligibility_asof)
#   perfiles           perfil as-of del proveedor de cada consulta (gold_provider_profile_asof)
#
# todo lo que depende del lunes t sale de las macros de pipelines/asof.sql. ninguna tabla usa
# candidate_source, estado_item ni fuentes para decidir algo: solo se guardan para trazar.

import datetime as dt, json, os, platform, sys, time

import duckdb
import yaml

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
import contratos, protocolo  # noqa: E402
from plata import git, huella_contenido, sha256  # noqa: E402

CONTRATO = os.path.join(RAIZ, "contracts", "gold", "_gold.yml")
REGLAS = os.path.join(RAIZ, "rules", "v1.yaml")
LLAVES = {"candidatos": "candidato_key", "interacciones": "interaccion_key", "items_versionados": "version_key",
          "consultas": "consulta_key", "elegibilidad": "elegibilidad_key", "perfiles": "perfil_key"}


def conectar(silver, memoria="4GB"):
    # mismas tablas y mismas macros que tests/temporal; items sin los textos largos para que entre en memoria
    con = duckdb.connect()
    con.execute(f"set memory_limit='{memoria}'")
    for t in ["items", "ofertas", "adjudicaciones", "actores", "remype", "sanciones", "sanciones_cobertura",
              "consorcio_integrantes", "pac_lineas"]:
        ruta = f"{silver}/{t}.parquet"
        if t == "items":
            con.execute(f"""create table items as select * exclude (descripcion_proceso, descripcion_item,
                            descripcion_item_original, cubso_descripcion) from read_parquet('{ruta}')""")
        elif t == "pac_lineas":
            con.execute(f"create view pac_lineas as select * from read_parquet('{ruta}')")
        else:
            con.execute(f"create table {t} as select * from read_parquet('{ruta}')")
    with open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8") as f:
        con.execute(f.read())
    # seleccion de la muestra de entrenamiento as-of el corte (ADR-010, dictamen E3 punto 1): activos_asof/etiquetas_asof
    with open(os.path.join(RAIZ, "pipelines", "asof_muestreo.sql"), encoding="utf-8") as f:
        con.execute(f.read())
    return con


def todos_los_lunes(desde=dt.date(2019, 1, 7), hasta=dt.date(2026, 9, 28)):
    return protocolo.semanas(desde, (hasta - desde).days // 7 + 1)


def fechas_de_candidatos():
    # los lunes de siempre mas las fechas del piloto diario, que no caen en lunes (ADR-011)
    return sorted(set(todos_los_lunes()) | set(protocolo.fechas_piloto()))


def candidatos(con):
    con.execute("""create or replace temp table c (lunes date, item_key varchar, candidate_source varchar,
                   source_snapshot date)""")
    for t in fechas_de_candidatos():
        con.execute("insert into c select $t, item_key, candidate_source, source_snapshot from items_abiertos($t)",
                    {"t": t})
    return """
        select c.lunes || '|' || c.item_key as candidato_key, c.lunes, c.item_key, i.visible_desde, i.abierto_hasta,
            'v1' as rule_version, c.candidate_source, c.source_snapshot
        from c join items i using (item_key)
        order by c.lunes, c.item_key"""


def interacciones():
    # v1: solo lo que el proveedor hizo con su RUC. v2 suma lo que hizo dentro de un consorcio, con menos peso.
    # la lista de integrantes solo se conoce cuando el consorcio gana algo, asi que una fila v2 se conoce
    # recien cuando se conocen la oferta y la primera buena pro del consorcio.
    return """
        with integrantes as (
            select distinct consorcio_actor_id, integrante_actor_id, min(anio) over (partition by consorcio_actor_id) as anio
            from consorcio_integrantes where tipo_integrante = 'proveedor'
        ),
        membresia as (
            select i.consorcio_actor_id, i.integrante_actor_id,
                coalesce(min(a.conocida_desde), make_date(min(i.anio) + 1, 1, 1)) as conocida_desde
            from integrantes i
            left join adjudicaciones a on a.ganador_actor_id = i.consorcio_actor_id
            group by all
        ),
        filas as (
            select o.postor_actor_id as actor_id, o.item_key, 'postulo' as nivel, 1.0::double as peso,
                null::varchar as consorcio_actor_id, 'v1' as attribution_rule,
                coalesce(o.fecha_presentacion_oferta, o.cierre_item, o.fecha_convocatoria::date) as event_time,
                o.conocida_desde, o.source_archivo, o.source_snapshot
            from ofertas o where o.tipo_postor = 'proveedor'
            union all
            select a.ganador_actor_id, a.item_key, 'gano', 1.0, null, 'v1',
                coalesce(a.fecha_buena_pro, a.conocida_desde - 1), a.conocida_desde, a.source_archivo, a.source_snapshot
            from adjudicaciones a where a.tipo_ganador = 'proveedor'
            union all
            select m.integrante_actor_id, o.item_key, 'postulo_en_consorcio', 0.5, o.postor_actor_id, 'v2',
                coalesce(o.fecha_presentacion_oferta, o.cierre_item, o.fecha_convocatoria::date),
                greatest(o.conocida_desde, m.conocida_desde), o.source_archivo, o.source_snapshot
            from ofertas o join membresia m on m.consorcio_actor_id = o.postor_actor_id
            where o.tipo_postor = 'consorcio'
            union all
            select m.integrante_actor_id, a.item_key, 'gano_en_consorcio', 0.5, a.ganador_actor_id, 'v2',
                coalesce(a.fecha_buena_pro, a.conocida_desde - 1), greatest(a.conocida_desde, m.conocida_desde),
                a.source_archivo, a.source_snapshot
            from adjudicaciones a join membresia m on m.consorcio_actor_id = a.ganador_actor_id
            where a.tipo_ganador = 'consorcio'
        )
        select actor_id || '|' || item_key || '|' || nivel || '|' || coalesce(consorcio_actor_id, '') as interaccion_key,
            actor_id, item_key, nivel, peso, consorcio_actor_id, attribution_rule, event_time, conocida_desde,
            source_archivo, source_snapshot
        from filas
        order by actor_id, item_key, nivel, consorcio_actor_id"""


def items_versionados(silver):
    # producto B: una version por item (la convocatoria se observa una vez). producto A: las versiones del PAC.
    # nunca se mezclan sin source_type (ADR-003). estado_visible es lo que se veia al publicar, no el resultado.
    return f"""
        select 'convocatoria|' || item_key as version_key, item_key, 'convocatoria' as source_type,
            item_key as source_id, visible_desde as valid_from, null::date as valid_to, source_snapshot as observed_at,
            objeto, familia_proceso, codigo_entidad, departamento, provincia, distrito, cubso,
            descripcion_item as descripcion, monto_referencial as monto_visible, moneda,
            abierto_hasta as plazo_visible, 'convocado' as estado_visible,
            source_archivo, source_snapshot, source_sha256
        from read_parquet('{silver}/items.parquet')
        union all
        select 'pac|' || linea_key, 'pac:' || pac_key, 'pac', pac_key, valid_from, valid_to, source_snapshot,
            objeto, null, codigo_entidad, departamento, provincia, distrito, null,
            descripcion_item, null, null, null, 'planificado', source_archivo, source_snapshot, source_sha256
        from read_parquet('{silver}/pac_lineas.parquet')
        order by version_key"""


def lunes_de_consultas():
    # fecha de decision -> rol -> corte. el piloto diario repite los lunes de C1 con su rol propio, para que todas
    # sus fechas queden en una sola carpeta de features (ADR-011).
    # entrenamiento es por corte (dictamen E3 punto 1): la muestra se elige as-of el limite del corte, asi que un
    # mismo lunes puede entrenar varios cortes con muestras distintas. su valor es la lista de cortes, no un corte.
    roles = {}
    for t in protocolo.lunes_evaluados():
        roles.setdefault(t, {})["evaluacion"] = protocolo.corte_de(t)
    for t in protocolo.lunes_confirmacion():
        roles.setdefault(t, {})["confirmacion"] = protocolo.corte_de(t)
    for t in protocolo.fechas_piloto():
        roles.setdefault(t, {})["diario"] = protocolo.CORTE_PILOTO
    for corte in list(protocolo.CORTES) + list(protocolo.CONFIRMACION):
        for t in protocolo.lunes_de_entrenamiento(corte):
            roles.setdefault(t, {}).setdefault("entrenamiento", []).append(corte)
    return dict(sorted(roles.items()))


def consultas_y_perfiles(con):
    # por lunes: proveedores activos (con oferta a algun candidato), regla de sanciones, muestra determinista
    # (ADR-010) y perfil as-of de los proveedores elegidos
    verificable_desde = con.execute("select sanciones_verificables_desde()").fetchone()[0]
    for tabla, columnas in [
        ("q", "consulta_key varchar, query_id varchar, rol varchar, actor_id varchar, lunes date, corte varchar, "
              "orden_muestra integer, n_activos_lunes integer, n_candidatos integer, n_positivos integer, n_ganados integer"),
        ("e", "elegibilidad_key varchar, actor_id varchar, lunes date, rule_id varchar, rule_version varchar, "
              "tipo varchar, resultado varchar, reason_code varchar, fuente varchar, verificable_desde date"),
        ("impedidos", "lunes date, activos integer, activos_impedidos integer")]:
        con.execute(f"create or replace temp table {tabla} ({columnas})")
    perfiles = []
    for t, roles in lunes_de_consultas().items():
        p = {"t": t}
        con.execute("""
            create or replace temp table activos as
            select o.postor_actor_id as actor_id, count(*) as n_positivos,
                count(*) filter (where g.item_key is not null) as n_ganados
            from items_abiertos($t) a
            join ofertas o using (item_key)
            join actores ac on ac.actor_id = o.postor_actor_id and ac.ruc_valido
            left join adjudicaciones g on g.item_key = o.item_key and g.ganador_actor_id = o.postor_actor_id
            where o.tipo_postor = 'proveedor'
            group by 1""", p)
        # regla no_impedido (rules/v1.yaml): solo se aplica cuando es verificable
        con.execute("""
            create or replace temp table impedido as
            select distinct actor_id from sancionados_asof($t) where $t >= sanciones_verificables_desde()""", p)
        n_cand = con.execute("select count(*) from items_abiertos($t)", p).fetchone()[0]
        con.execute("""insert into impedidos select $t, count(*), count(*) filter (where actor_id in (select actor_id from impedido))
                       from activos""", p)
        # evaluacion, confirmacion y diario: poblacion de verdad (quien oferto), top-500 de activos (todas las ofertas)
        for rol, corte in sorted((r, c) for r, c in roles.items() if r != "entrenamiento"):
            con.execute(f"""
                insert into q
                select $rol || '|' || actor_id || '|' || $t, actor_id || '|' || $t, $rol, actor_id, $t, $corte, orden,
                    (select count(*) from activos), $n_cand, n_positivos, n_ganados
                from (select *, row_number() over (order by md5(actor_id || '|' || $t)) as orden
                      from activos where actor_id not in (select actor_id from impedido))
                where orden <= {protocolo.CONSULTAS_EVALUACION}""",
                        {**p, "rol": rol, "corte": corte, "n_cand": n_cand})
        # entrenamiento: una muestra por corte, elegida as-of el limite del corte (dictamen E3 punto 1). no puede
        # mirar ofertas conocidas despues de c. la consulta_key lleva el corte para seguir siendo unica.
        for c in roles.get("entrenamiento", []):
            con.execute("create or replace temp table aa as select * from activos_asof($t, $cdate)",
                        {**p, "cdate": protocolo.inicio_de(c)})
            con.execute(f"""
                insert into q
                select 'entrenamiento|' || $corte || '|' || actor_id || '|' || $t, actor_id || '|' || $t,
                    'entrenamiento', actor_id, $t, $corte, orden,
                    (select count(*) from aa), $n_cand, n_positivos, n_ganados
                from (select *, row_number() over (order by md5(actor_id || '|' || $t || '|e')) as orden
                      from aa where actor_id not in (select actor_id from impedido))
                where orden <= {protocolo.CONSULTAS_ENTRENAMIENTO}""",
                        {**p, "corte": c, "n_cand": n_cand})
        con.execute("create or replace temp table s as select distinct actor_id from q where lunes = $t", p)
        con.execute("""
            insert into e
            select actor_id || '|' || $t || '|no_impedido', actor_id, $t, 'no_impedido', 'v1', 'dura',
                case when $t < $desde then 'no_verificable' when actor_id in (select actor_id from impedido)
                     then 'no_cumple' else 'cumple' end,
                case when actor_id in (select actor_id from impedido) then 'PROVEEDOR_IMPEDIDO' end,
                'sanciones', $desde
            from s
            union all
            select actor_id || '|' || $t || '|rnp_vigente', actor_id, $t, 'rnp_vigente', 'v1', 'dura', 'no_verificable',
                null, 'ninguna', null
            from s""", {**p, "desde": verificable_desde})
        perfiles.append(perfil(con, t))
    return verificable_desde, perfiles


def perfil(con, t):
    # agregados de lo que ya se conocia el lunes t (ofertas y buenas pro conocidas, REMYPE as-of). regla v1:
    # solo ofertas con el propio RUC. tope de 1 700 UIT del ADR-002: solo excluye, no confirma.
    tope = protocolo.UIT[t.year] * protocolo.UIT_TOPE_MYPE
    return con.execute(f"""
        with o as (
            select o.postor_actor_id as actor_id, i.fecha_convocatoria as f, i.cubso, i.codigo_entidad,
                i.departamento, i.provincia, i.objeto,
                case when i.monto_referencial_soles > 0 then ln(i.monto_referencial_soles) end as lm
            from ofertas_conocidas($t) o join items i using (item_key)
            where o.tipo_postor = 'proveedor' and o.postor_actor_id in (select actor_id from s)
        ),
        g as (
            select ganador_actor_id as actor_id, count(*) as n_ganadas,
                count(*) filter (where fecha_buena_pro >= $t::date - 365) as n_ganadas_365,
                -- suma en decimal: la de double en paralelo cambia en el ultimo bit entre corridas
                coalesce(sum(monto_adjudicado_soles::decimal(18, 2)) filter (where fecha_buena_pro >= $t::date - 365), 0)::double as adjudicado_365
            from adjudicaciones_conocidas($t)
            where tipo_ganador = 'proveedor' and ganador_actor_id in (select actor_id from s)
            group by 1
        ),
        dep as (
            select actor_id, departamento from (select actor_id, departamento, count(*) as n from o
                                                 where departamento is not null group by 1, 2)
            qualify row_number() over (partition by actor_id order by n desc, departamento) = 1
        ),
        prov as (
            select actor_id, provincia from (select actor_id, provincia, count(*) as n from o
                                              where provincia is not null group by 1, 2)
            qualify row_number() over (partition by actor_id order by n desc, provincia) = 1
        ),
        a as (
            select actor_id, count(*) as n_ofertas, count(*) filter (where f >= $t::date - 365) as n_ofertas_365,
                ($t::date - max(f))::integer as dias_desde_ultima, ($t::date - min(f))::integer as antiguedad_dias,
                count(distinct cubso) as n_cubso, count(distinct codigo_entidad) as n_entidades,
                count(distinct departamento) as n_departamentos,
                median(lm) as monto_log_mediana, quantile_cont(lm, 0.1) as monto_log_p10,
                quantile_cont(lm, 0.9) as monto_log_p90, avg((objeto = 'Bien')::integer) as frac_bienes
            from o group by 1
        ),
        m as (select actor_id, condicion from mype_asof($t))
        select s.actor_id || '|' || $t as perfil_key, s.actor_id, $t::date as lunes,
            coalesce(a.n_ofertas, 0)::integer as n_ofertas, coalesce(a.n_ofertas_365, 0)::integer as n_ofertas_365,
            coalesce(g.n_ganadas, 0)::integer as n_ganadas, coalesce(g.n_ganadas_365, 0)::integer as n_ganadas_365,
            a.dias_desde_ultima, a.antiguedad_dias,
            coalesce(a.n_cubso, 0)::integer as n_cubso, coalesce(a.n_entidades, 0)::integer as n_entidades,
            coalesce(a.n_departamentos, 0)::integer as n_departamentos,
            dep.departamento as departamento_principal, prov.provincia as provincia_principal,
            a.monto_log_mediana, a.monto_log_p10, a.monto_log_p90, a.frac_bienes,
            coalesce(g.adjudicado_365, 0) as adjudicado_365_soles,
            case when coalesce(g.adjudicado_365, 0) > {tope} then 'no_mype_por_ventas'
                 when m.condicion is not null then 'acreditada' else 'sin_informacion' end as mype_estado,
            case when coalesce(g.adjudicado_365, 0) <= {tope} then m.condicion end as mype_condicion,
            coalesce(a.n_ofertas, 0) > 0 as con_historial,
            case when coalesce(a.n_ofertas, 0) = 0 then 'sin_historial' when a.n_ofertas < 5 then '1-4'
                 when a.n_ofertas < 50 then '5-49' else '50+' end as actividad,
            case when coalesce(a.n_ofertas, 0) = 0 then 'sin_historial'
                 when dep.departamento in ('LIMA', 'CALLAO') then 'lima_callao' else 'resto' end as region
        from s
        left join a using (actor_id) left join g using (actor_id) left join dep using (actor_id)
        left join prov using (actor_id) left join m using (actor_id)
        order by s.actor_id""", {"t": t}).to_arrow_table()


def validar_llaves(con, gold):
    errores = []
    for tabla, llave in LLAVES.items():
        n, u = con.execute(f"select count(*), count(distinct {llave}) from read_parquet('{gold}/{tabla}.parquet')").fetchone()
        if n != u:
            errores.append(f"{tabla}: {n - u} llaves repetidas en {llave}")
    return errores


def construir(datos=RAIZ):
    t0 = time.time()
    silver = os.path.join(datos, "data", "silver").replace("\\", "/")
    gold = os.path.join(datos, "data", "gold").replace("\\", "/")
    os.makedirs(gold, exist_ok=True)
    corrida = {"run_id": dt.datetime.now().strftime("%Y%m%dT%H%M%S"),
               "inicio": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "git_commit": git("rev-parse", "HEAD"),
               "git_cambios_sin_commit": bool(git("status", "--porcelain", "--untracked-files=no")),
               "git_sin_seguimiento": [x[3:] for x in (git("status", "--porcelain") or "").splitlines() if x.startswith("??")],
               "python": platform.python_version(), "duckdb": duckdb.__version__,
               "reglas": yaml.safe_load(open(REGLAS, encoding="utf-8"))["version"],
               "reglas_sha256": sha256(REGLAS)}
    corrida["plata"] = {os.path.basename(p): sha256(p) for p in sorted(
        os.path.join(silver, f) for f in os.listdir(silver) if f.endswith(".parquet"))}

    con = conectar(silver)
    print("1. candidatos")
    con.execute(f"copy ({candidatos(con)}) to '{gold}/candidatos.parquet' (format parquet)")
    print("2. interacciones")
    con.execute(f"copy ({interacciones()}) to '{gold}/interacciones.parquet' (format parquet)")
    print("3. items versionados")
    con.execute(f"copy ({items_versionados(silver)}) to '{gold}/items_versionados.parquet' (format parquet)")
    print("4. consultas, elegibilidad y perfiles")
    desde, perfiles = consultas_y_perfiles(con)
    corrida["sanciones_verificables_desde"] = str(desde)
    import pyarrow as pa
    con.register("perfiles_arrow", pa.concat_tables(perfiles))
    con.execute(f"copy (select * from perfiles_arrow order by lunes, actor_id) to '{gold}/perfiles.parquet' (format parquet)")
    con.execute(f"""copy (select q.consulta_key, q.query_id, q.rol, q.actor_id, q.lunes, q.corte, q.orden_muestra,
                        q.n_activos_lunes, q.n_candidatos, q.n_positivos, q.n_ganados,
                        p.con_historial, p.actividad, p.mype_estado, p.region
                    from q join perfiles_arrow p on p.actor_id = q.actor_id and p.lunes = q.lunes
                    order by q.lunes, q.rol, q.orden_muestra) to '{gold}/consultas.parquet' (format parquet)""")
    con.execute(f"copy (select * from e order by lunes, actor_id, rule_id) to '{gold}/elegibilidad.parquet' (format parquet)")
    corrida["impedidos"] = {"activos": 0, "activos_impedidos": 0}
    corrida["impedidos"]["activos"], corrida["impedidos"]["activos_impedidos"] = map(
        int, con.execute("select sum(activos), sum(activos_impedidos) from impedidos").fetchone())

    print("5. contratos y llaves")
    resultados = contratos.main(carpeta=gold, contrato=CONTRATO)
    corrida["contratos"] = {r["tabla"]: ("ok" if not r["errores"] else r["errores"]) for r in resultados}
    errores = validar_llaves(con, gold)
    corrida["llaves"] = errores or "ok"
    if errores or any(r["errores"] for r in resultados):
        sys.exit(f"ERROR: oro no cumple su contrato {errores}")

    print("6. huellas")
    corrida["oro"] = {t: {"contenido": huella_contenido(con, f"{gold}/{t}.parquet"), "sha256": sha256(f"{gold}/{t}.parquet")}
                      for t in LLAVES}
    corrida["resumen"] = dict(con.execute(f"""select rol || '_' || coalesce(corte, 'todos'), count(*)
                                               from read_parquet('{gold}/consultas.parquet') group by 1 order by 1""").fetchall())
    corrida["segundos"] = round(time.time() - t0, 1)
    carpeta = os.path.join(gold, "_corridas")
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, corrida["run_id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(corrida, f, ensure_ascii=False, indent=2)
    print(f"listo en {corrida['segundos']} s; registro en data/gold/_corridas/{corrida['run_id']}.json")
    return corrida


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    construir()
