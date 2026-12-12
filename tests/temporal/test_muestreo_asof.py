# Regresion de fuga por seleccion de la muestra (dictamen del Entregable 3, punto 1).
#
# El problema: la muestra de ENTRENAMIENTO se arma antes de aplicar el limite del corte c. En pipelines/oro.py la
# tabla `activos` cuenta ofertas sin filtrar conocida_desde, y en ml/features.py la etiqueta y el cupo de negativos
# se deciden con todas las ofertas. Una oferta que recien se conoce DESPUES de c puede:
#   (a) meter a un actor tardio al cupo de 200, desplazando a uno valido, y
#   (b) sacar a un item del pool de negativos (queda como positivo futuro) y cambiar que 100 negativos se muestrean.
# Luego ml/modelos.py descarta esas filas por corte, pero el desplazamiento ya ocurrio.
#
# La correccion: seleccionar y etiquetar AS-OF d (para entrenar, d = inicio del corte). Las macros activos_asof y
# etiquetas_asof (pipelines/asof_oro.sql) hacen eso. Esta prueba modifica SOLO el futuro (agrega una oferta con
# conocida_desde > c) y verifica que la muestra corregida no cambia, mientras que la actual si cambia. Incluye un
# evento conocido EXACTAMENTE en el limite (entra) y otro posterior (no entra).

import hashlib, os

import duckdb
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(RAIZ, "pipelines", "asof.sql"), encoding="utf-8") as f:
    ASOF = f.read()            # items_abiertos y demas reglas as-of
with open(os.path.join(RAIZ, "pipelines", "asof_muestreo.sql"), encoding="utf-8") as f:
    ASOF_MUESTREO = f.read()   # activos_asof y etiquetas_asof (seleccion de la muestra as-of el corte)

T = "2025-01-06"          # lunes de entrenamiento
C = "2025-02-17"          # inicio del corte (limite de entrenamiento)
POSTERIOR = "2025-03-10"  # una oferta conocida despues de C: no puede entrar a la muestra de C
N_ACTORES = 8             # cupo de la muestra, para que desplazar sea observable


def orden_md5(actor_id, sal="|e"):
    return hashlib.md5(f"{actor_id}|{T}{sal}".encode()).hexdigest()


# ids deterministas: el actor tardio es el de menor md5, asi el muestreo actual siempre lo pone primero (y desplaza
# al valido de mayor md5). Los 8 primeros validos llenan el cupo exacto.
_POOL = sorted((f"20{n:09d}" for n in range(1, 60)), key=orden_md5)
TARDIO = _POOL[0]
VALIDOS = _POOL[1:1 + N_ACTORES]
DESPLAZADO = max(VALIDOS, key=orden_md5)   # el valido que el actor tardio echaria del cupo


def conexion(con_oferta_tardia, con_oferta_en_el_limite=False):
    c = duckdb.connect()
    # 8 items abiertos el lunes T; cada valido oferta a uno distinto
    items = ", ".join(f"('i{k}', 'convocatorias', true, 'Bien', date '2024-12-15', date '2025-01-20')"
                      for k in range(1, N_ACTORES + 1))
    c.execute(f"""create table items as
        select item_key, candidate_source, 'x.xlsx' as source_archivo, date '2026-09-30' as source_snapshot,
               competitivo, objeto, visible_desde, abierto_hasta
        from (values {items}) t(item_key, candidate_source, competitivo, objeto, visible_desde, abierto_hasta)""")
    c.execute(f"""create table actores as select actor_id, true as ruc_valido from (values
        {', '.join(f"('{a}')" for a in _POOL)}) t(actor_id)""")

    ofertas = [(f"of_{a}", f"i{i + 1}", a, "2025-01-13") for i, a in enumerate(VALIDOS)]
    if con_oferta_en_el_limite:
        # evento conocido EXACTAMENTE en el limite C: debe entrar (conocida_desde <= C)
        ofertas.append(("of_limite", "i1", VALIDOS[0], C))
    if con_oferta_tardia:
        # evento POSTERIOR al limite: el actor tardio oferta al item i1 pero se conoce despues de C
        ofertas.append(("of_tardia", "i1", TARDIO, POSTERIOR))
    filas = ", ".join(f"('{k}', '{it}', '{a}', 'proveedor', date '{d}')" for k, it, a, d in ofertas)
    c.execute(f"""create table ofertas as
        select oferta_key, item_key, postor_actor_id, tipo_postor, conocida_desde
        from (values {filas}) t(oferta_key, item_key, postor_actor_id, tipo_postor, conocida_desde)""")
    # sin adjudicaciones en este escenario: la tabla existe vacia con el esquema que usan las macros
    c.execute("""create table adjudicaciones as
                 select item_key, postor_actor_id as ganador_actor_id, conocida_desde
                 from ofertas where false""")
    # tablas vacias que asof.sql referencia en sus macros (duckdb valida que existan al crearlas)
    c.execute("create table remype(ruc varchar, actor_id varchar, condicion varchar, valid_from date)")
    c.execute("create table sanciones(actor_id varchar, codigo varchar, tipo varchar, aplicable boolean, "
              "fecha_inicio date, fecha_fin date)")
    c.execute("create table sanciones_cobertura(tipo varchar, cobertura_desde date)")
    c.execute("create table pac_lineas(linea_key varchar, valid_from date, valid_to date)")
    c.execute(ASOF)
    c.execute(ASOF_MUESTREO)
    return c


def muestra_actual(con, n=N_ACTORES):
    # replica pipelines/oro.py: activos SIN filtro as-of, y top-n por md5
    return {r[0] for r in con.execute(f"""
        select actor_id from (
            select o.postor_actor_id as actor_id,
                   row_number() over (order by md5(o.postor_actor_id || '|' || date '{T}' || '|e')) as orden
            from items_abiertos(date '{T}') a
            join ofertas o using (item_key)
            join actores ac on ac.actor_id = o.postor_actor_id and ac.ruc_valido
            where o.tipo_postor = 'proveedor'
            group by 1)
        where orden <= {n}""").fetchall()}


def muestra_corregida(con, d=C, n=N_ACTORES):
    # usa activos_asof(t, d): solo ofertas conocidas hasta d
    return {r[0] for r in con.execute(f"""
        select actor_id from (
            select actor_id, row_number() over (order by md5(actor_id || '|' || date '{T}' || '|e')) as orden
            from activos_asof(date '{T}', date '{d}'))
        where orden <= {n}""").fetchall()}


# --------------------------------------------------------------------------- seleccion de actores

def test_la_muestra_actual_cambia_al_agregar_una_oferta_futura():
    # demuestra el defecto: una oferta conocida DESPUES del corte entra a la muestra y desplaza a un actor valido
    sin_futuro = muestra_actual(conexion(con_oferta_tardia=False))
    con_futuro = muestra_actual(conexion(con_oferta_tardia=True))
    assert sin_futuro != con_futuro
    assert TARDIO in con_futuro          # el actor tardio se coló
    assert DESPLAZADO not in con_futuro  # y echó a un valido


def test_la_muestra_corregida_es_invariante_al_futuro():
    # la correccion: agregar la misma oferta futura no cambia nada (modifica solo el futuro)
    sin_futuro = muestra_corregida(conexion(con_oferta_tardia=False))
    con_futuro = muestra_corregida(conexion(con_oferta_tardia=True))
    assert sin_futuro == con_futuro
    assert TARDIO not in con_futuro      # el actor tardio no entra as-of C
    assert con_futuro == set(VALIDOS)    # exactamente los 8 validos


def test_una_oferta_exactamente_en_el_limite_si_entra():
    # borde: conocida_desde == C cuenta como conocida (<=), no es futuro
    con = conexion(con_oferta_tardia=False, con_oferta_en_el_limite=True)
    assert con.execute(f"""select count(*) from activos_asof(date '{T}', date '{C}')
                           where actor_id = '{VALIDOS[0]}'""").fetchone()[0] == 1


# --------------------------------------------------------------------------- etiqueta y cupo de negativos

def test_un_positivo_futuro_no_es_positivo_asof_el_corte():
    # el item i1, ofertado por el actor tardio solo despues de C, no debe aparecer como positivo conocido en C:
    # as-of C compite como negativo, no entra con pase libre al cupo de pares
    con = conexion(con_oferta_tardia=True)
    etiquetas = con.execute(f"""select actor_id, item_key from etiquetas_asof(date '{T}', date '{C}')""").fetchall()
    assert (TARDIO, "i1") not in {(a, it) for a, it in etiquetas}
    # y el mismo par si aparece cuando el corte es posterior a la oferta
    etiquetas2 = con.execute(f"""select actor_id, item_key from etiquetas_asof(date '{T}', date '{POSTERIOR}')""").fetchall()
    assert (TARDIO, "i1") in {(a, it) for a, it in etiquetas2}


# --------------------------------------------------------------------------- por que un lunes necesita dos muestras

def test_el_mismo_lunes_da_muestras_distintas_en_dos_cortes():
    # la razon de fondo: con dos limites distintos (c1 < c2) la poblacion valida del MISMO lunes cambia, asi que la
    # muestra de entrenamiento tiene que ser por corte, no una sola por lunes
    con = conexion(con_oferta_tardia=True)
    antes = muestra_corregida(con, d=C)              # el actor tardio no existe aun
    despues = muestra_corregida(con, d=POSTERIOR)    # su oferta ya se conoce
    assert TARDIO not in antes
    assert TARDIO in despues
    assert antes != despues
