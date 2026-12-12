# features proveedor x item de cada lunes (ADR-010)
#
# uso: python ml/features.py                    evaluacion y entrenamiento, regla de atribucion v1
#      python ml/features.py --regla v2         analisis de sensibilidad de consorcios (ADR-005)
#      python ml/features.py --lunes 2025-06-02 un solo lunes (para probar)
#
# por cada lunes con consultas (data/gold/consultas.parquet) escribe
#   data/gold/features[_v2]/<rol>/lunes=<fecha>.parquet
#     evaluacion:    cada consulta contra todos sus candidatos (para ordenar el conjunto completo)
#     confirmacion:  igual, para el corte C5 del ADR-011
#     diario:        igual, para el piloto de decision diaria; ahi la fecha puede no ser lunes
#     entrenamiento: cada consulta contra sus positivos y 100 candidatos al azar (md5, determinista)
#
# lo del proveedor sale de interacciones_conocidas(t, regla) (pipelines/asof_oro.sql) y del perfil as-of de oro.
# las etiquetas (postulo, gano) son resultados: se guardan para evaluar y entrenar, nunca entran como feature.
# tampoco entran candidate_source, estado_item ni fuentes.

import argparse, datetime as dt, json, os, sys, time

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import scipy.sparse as sp
from sklearn.preprocessing import normalize

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
import protocolo  # noqa: E402
from plata import sha256  # noqa: E402

FAMILIAS = {
    "actividad": ["p_log_ofertas", "p_log_ofertas_365", "p_log_ganadas", "p_tasa_exito", "p_log_dias_ultima",
                  "p_log_antiguedad", "p_log_n_cubso", "p_log_n_entidades", "p_n_departamentos", "p_frac_bienes",
                  "p_con_historial"],
    "rubro": ["x_cubso_n", "x_cubso_365", "x_grupo_n", "x_grupo_365", "x_grupo_share", "x_grupo_ganadas",
              "x_grupo_dias"],
    "entidad": ["x_entidad_n", "x_entidad_365", "x_entidad_ganadas", "x_entidad_dias"],
    "geografia": ["x_depto_share", "x_prov_share", "x_depto_principal", "i_lima"],
    "monto": ["i_log_monto", "x_monto_dif", "x_monto_en_rango", "p_monto_mediana"],
    "texto": ["x_texto_cos"],
    "item": ["i_bien", "i_reconvocatoria", "i_dias_restantes", "i_dias_visible", "i_familia",
             "i_grupo_ofertas_item", "i_grupo_proveedores", "i_entidad_ofertas_item"],
    "mype": ["p_mype_acreditada", "p_mype_condicion", "p_no_mype_ventas"],
    "popularidad": ["m0_pop", "pop_global"],
}
FEATURES = [f for fs in FAMILIAS.values() for f in fs]
CATEGORICAS = ["i_familia"]
# x_emb_cos (M5, ADR-015) y x_bm25 (M6, ADR-016) se escriben en los parquet pero NO entran en FEATURES: M2 y
# todo lo de las fases 2 y 3 se entrenan con las 44 columnas de arriba y se reproducen igual. M5 y M6 las piden
# aparte, igual que ml/frio.py pide las suyas. Si falta su fuente en data/gold la columna sale nula y nada mas cambia.
EXTRA = ["x_emb_cos", "x_bm25"]
FAMILIAS_PROCESO = ["Adjudicación Abreviada", "Adjudicación Simplificada", "Comparación de Precios",
                    "Concurso Público", "Licitación Pública", "Otros", "Régimen/Proc. Especial", "Subasta Inversa"]


def ejecutar(con, sql, p=None):
    # duckdb exige que se usen todos los parametros que se pasan: se pasan solo los que aparecen en el sql
    p = {k: v for k, v in (p or {}).items() if f"${k}" in sql}
    return con.execute(sql, p) if p else con.execute(sql)


class Contexto:
    # tablas de oro y de texto en memoria; se cargan una vez para todos los lunes
    def __init__(self, datos=RAIZ, regla="v1", memoria="5GB"):
        self.regla = regla
        silver = os.path.join(datos, "data", "silver").replace("\\", "/")
        gold = os.path.join(datos, "data", "gold").replace("\\", "/")
        texto = f"{gold}/texto"
        self.con = con = duckdb.connect()
        ejecutar(con, f"set memory_limit='{memoria}'")
        ejecutar(con, "set enable_progress_bar=false")
        familias = ", ".join(f"('{f}', {k})" for k, f in enumerate(FAMILIAS_PROCESO))
        ejecutar(con, f"""
            create table it as
            select i.item_key, t.fila, t.grupo, i.cubso, i.codigo_entidad, i.departamento, i.provincia,
                i.objeto, i.fecha_convocatoria, i.visible_desde, i.abierto_hasta, i.n_convocatoria,
                i.monto_referencial_soles, coalesce(fp.k, -1) as familia
            from read_parquet('{silver}/items.parquet') i
            join read_parquet('{texto}/items_indice.parquet') t using (item_key)
            left join (values {familias}) fp(f, k) on fp.f = i.familia_proceso""")
        for t in ["interacciones", "candidatos", "elegibilidad", "perfiles", "consultas"]:
            ejecutar(con, f"create table {t} as select * from read_parquet('{gold}/{t}.parquet')")
        with open(os.path.join(RAIZ, "pipelines", "asof_oro.sql"), encoding="utf-8") as f:
            ejecutar(con, f.read())
        self.X = sp.load_npz(f"{texto}/items_tfidf.npz").tocsr()
        # BM25 de M6 (ADR-016): frecuencias crudas para la consulta del proveedor y pesos BM25 del lado documento.
        # son del mismo vocabulario que X, asi que la columna y la disciplina temporal son las de x_texto_cos.
        self.Craw = sp.load_npz(f"{texto}/items_counts.npz").tocsr() if os.path.exists(f"{texto}/items_counts.npz") else None
        self.B = sp.load_npz(f"{texto}/items_bm25.npz").tocsr() if os.path.exists(f"{texto}/items_bm25.npz") else None
        self.huella = {"oro": ultima_corrida(gold), "texto_sha256": json.load(open(f"{texto}/meta.json"))["sha256"]}
        # embeddings de M5 (ADR-015). mmap: solo se leen las filas que hace falta, asi no entra 1 GB a memoria
        emb = f"{gold}/embeddings"
        self.E = None
        if os.path.exists(f"{emb}/items_emb.npy"):
            E = np.load(f"{emb}/items_emb.npy", mmap_mode="r")
            n = ejecutar(con, "select count(*) from it").fetchone()[0]
            if E.shape[0] != n:
                sys.exit(f"ERROR: items_emb.npy tiene {E.shape[0]} filas y hay {n} items. "
                         f"la matriz quedo a medias o es de otra corrida: rehacer con make embeddings")
            self.E = E
            self.huella["emb_sha256"] = json.load(open(f"{emb}/meta.json"))["sha256"]

    def lunes(self, t, rol, corte=None):
        # entrenamiento (dictamen E3 punto 1): la muestra, los candidatos y la etiqueta se toman AS-OF el limite del
        # corte c. las features siguen siendo as-of el lunes t (lo que se sabia al decidir); lo as-of c es solo que
        # candidatos entren (cerrados antes de c) y la etiqueta (oferta conocida antes de c, si no, compite como
        # negativo). evaluacion/confirmacion/diario no cambian: poblacion y etiqueta son la verdad observada.
        entren = rol == "entrenamiento"
        c = protocolo.inicio_de(corte) if entren else None
        p = {"t": t, "rol": rol, "regla": self.regla, "corte": corte, "cdate": c}
        con = self.con
        filtro_corte = "and corte = $corte" if entren else ""
        ejecutar(con, f"""create or replace temp table q as
                       select actor_id, (row_number() over (order by orden_muestra) - 1)::integer as qi
                       from consultas where lunes = $t and rol = $rol {filtro_corte}""", p)
        if ejecutar(con, "select count(*) from q").fetchone()[0] == 0:
            return None
        # candidatos: todos los del lunes; en entrenamiento solo los cerrados antes de c (su resultado ya se sabia)
        filtro_cerrado = "and it.abierto_hasta + 1 <= $cdate::date" if entren else ""
        ejecutar(con, f"""create or replace temp table cand as
                       select it.*, (row_number() over (order by c.item_key) - 1)::integer as ci
                       from candidatos c join it using (item_key) where c.lunes = $t {filtro_cerrado}""", p)
        # etiquetas (resultado): oferta con su propio RUC y si gano. solo para evaluar/entrenar. en entrenamiento se
        # cuentan solo las conocidas hasta c: una oferta posterior no es positivo as-of c y compite como negativo
        filtro_conocida = "and conocida_desde <= $cdate::date" if entren else ""
        ejecutar(con, f"""create or replace temp table lab as
                       select actor_id, item_key, max((nivel = 'postulo')::integer)::tinyint as label,
                           max((nivel = 'gano')::integer)::tinyint as gano,
                           min(conocida_desde) filter (where nivel = 'postulo') as oferta_conocida_desde
                       from interacciones
                       where attribution_rule = 'v1' and nivel in ('postulo', 'gano') {filtro_conocida}
                         and actor_id in (select actor_id from q) and item_key in (select item_key from cand)
                       group by 1, 2""", p)
        # pares: el conjunto de candidatos de cada consulta es el de candidatos_de(actor, t): todos los del lunes
        # salvo que una regla dura de proveedor no se cumpla (rules/v1.yaml)
        elegible = """not exists (select 1 from elegibilidad e where e.actor_id = q.actor_id and e.lunes = $t
                                  and e.resultado = 'no_cumple')"""
        if rol != "entrenamiento":
            ejecutar(con, f"""create or replace temp table pares as
                            select q.qi, q.actor_id, c.ci, c.item_key from q cross join cand c where {elegible}""", p)
        else:
            ejecutar(con, f"""create or replace temp table pares as
                select q.qi, q.actor_id, c.ci, c.item_key
                from q cross join cand c left join lab l on l.actor_id = q.actor_id and l.item_key = c.item_key
                where {elegible}
                qualify coalesce(l.label, 0) = 1
                    or row_number() over (partition by q.actor_id, coalesce(l.label, 0) = 1
                                          order by md5(q.actor_id || '|' || c.item_key || '|' || $t)) <= {protocolo.NEGATIVOS_ENTRENAMIENTO}""", p)
        self.historial(p)
        self.popularidad(p)
        tabla = ejecutar(con, SQL_PARES, p).to_arrow_table()
        cos = self.texto(tabla)
        tabla = tabla.append_column("x_texto_cos", pa.array(cos, pa.float32()))
        tabla = tabla.append_column("x_emb_cos", pa.array(self.embedding(tabla), pa.float32()))
        return tabla.append_column("x_bm25", pa.array(self.bm25(tabla), pa.float32()))

    def historial(self, p):
        # lo que cada proveedor de la muestra ya habia hecho en t (regla de atribucion v1 o v2, con su peso)
        con = self.con
        ejecutar(con, """create or replace temp table h as
            select x.actor_id, x.nivel in ('gano', 'gano_en_consorcio') as es_gano, x.peso, i.fila, i.cubso, i.grupo,
                i.codigo_entidad, i.departamento, i.provincia, i.fecha_convocatoria as f
            from interacciones_conocidas($t, $regla) x join it i using (item_key)
            where x.actor_id in (select actor_id from q)""", p)
        for nombre, llave in [("hc", "cubso"), ("hg", "grupo"), ("he", "codigo_entidad")]:
            ejecutar(con, f"""create or replace temp table {nombre} as
                select actor_id, {llave}, sum(peso) filter (where not es_gano) as n,
                    coalesce(sum(peso) filter (where not es_gano and f >= $t::date - 365), 0) as n_365,
                    coalesce(sum(peso) filter (where es_gano), 0) as ganadas,
                    ($t::date - max(f) filter (where not es_gano))::integer as dias
                from h where {llave} is not null group by 1, 2""", p)
        for nombre, llave in [("hd", "departamento"), ("hp", "provincia")]:
            ejecutar(con, f"""create or replace temp table {nombre} as
                select actor_id, {llave}, sum(peso) / sum(sum(peso)) over (partition by actor_id) as share
                from h where not es_gano and {llave} is not null group by 1, 2""")

    def popularidad(self, p):
        # mercado del ultimo anio conocido en t (ofertas v1 de todos los proveedores): competencia por grupo y
        # entidad, y popularidad segmentada para M0 (segmento = departamento principal as-of t de quien oferto)
        con = self.con
        ejecutar(con, """create or replace temp table mercado as
            select x.actor_id, i.grupo, i.codigo_entidad, i.departamento, i.item_key, i.fecha_convocatoria >= $t::date - 365 as reciente
            from interacciones_conocidas($t, 'v1') x join it i using (item_key)
            where x.nivel = 'postulo'""", p)
        ejecutar(con, """create or replace temp table segmento as
            select actor_id, departamento as segmento from (
                select actor_id, departamento, count(*) as n from mercado where departamento is not null group by 1, 2)
            qualify row_number() over (partition by actor_id order by n desc, departamento) = 1""")
        ejecutar(con, """create or replace temp table pg as
            select grupo, count(*) as n, count(distinct item_key) as items, count(distinct actor_id) as proveedores
            from mercado where reciente group by 1""")
        ejecutar(con, """create or replace temp table pe as
            select codigo_entidad, count(*) as n, count(distinct item_key) as items
            from mercado where reciente group by 1""")
        ejecutar(con, """create or replace temp table ps as
            select s.segmento, m.grupo, count(*) as n
            from mercado m join segmento s using (actor_id) where m.reciente group by 1, 2
            union all
            select 'NACIONAL', grupo, n from pg""")

    def texto(self, tabla):
        # similitud coseno entre el item y el perfil de texto del proveedor (suma tf-idf de sus ofertas conocidas)
        con = self.con
        nq = ejecutar(con, "select count(*) from q").fetchone()[0]
        filas_c = ejecutar(con, "select fila from cand order by ci").fetchnumpy()["fila"]
        h = ejecutar(con, """select q.qi, h.fila, sum(h.peso) as w from h join q using (actor_id)
                           where not h.es_gano group by 1, 2""").fetchnumpy()
        A = sp.csr_matrix((h["w"].astype(np.float32), (h["qi"], h["fila"])), shape=(nq, self.X.shape[0]))
        P = normalize(A @ self.X)
        S = (P @ self.X[filas_c].T).toarray().astype(np.float32)
        qi = tabla.column("qi").to_numpy()
        ci = tabla.column("ci").to_numpy()
        return S[qi, ci]

    def bm25(self, tabla):
        # puntaje BM25 del item candidato (documento) frente al perfil de texto del proveedor (consulta), ADR-016.
        # misma tabla h as-of t que texto(): la consulta es la suma pesada de las frecuencias crudas de los items a
        # los que oferto, normalizada en L2; el puntaje es su producto con los pesos BM25 del lado documento (self.B)
        if self.B is None or self.Craw is None:
            return np.full(tabla.num_rows, np.nan, dtype=np.float32)
        con = self.con
        nq = ejecutar(con, "select count(*) from q").fetchone()[0]
        filas_c = ejecutar(con, "select fila from cand order by ci").fetchnumpy()["fila"]
        h = ejecutar(con, """select q.qi, h.fila, sum(h.peso) as w from h join q using (actor_id)
                           where not h.es_gano group by 1, 2""").fetchnumpy()
        A = sp.csr_matrix((h["w"].astype(np.float32), (h["qi"], h["fila"])), shape=(nq, self.Craw.shape[0]))
        Q = normalize(A @ self.Craw)                           # consulta del proveedor: frecuencias crudas, L2
        S = (Q @ self.B[filas_c].T).toarray().astype(np.float32)
        return S[tabla.column("qi").to_numpy(), tabla.column("ci").to_numpy()]

    def embedding(self, tabla):
        # lo mismo que texto(), en el espacio denso de ml/embeddings.py (ADR-015). el perfil del proveedor es
        # la suma pesada de los embeddings de sus ofertas conocidas en t, normalizada
        if self.E is None:
            return np.full(tabla.num_rows, np.nan, dtype=np.float32)
        con = self.con
        nq = ejecutar(con, "select count(*) from q").fetchone()[0]
        filas_c = ejecutar(con, "select fila from cand order by ci").fetchnumpy()["fila"]
        h = ejecutar(con, """select q.qi, h.fila, sum(h.peso) as w from h join q using (actor_id)
                           where not h.es_gano group by 1, 2""").fetchnumpy()
        P = np.zeros((nq, self.E.shape[1]), dtype=np.float32)
        if len(h["qi"]):
            # del mmap solo se leen las filas que aparecen, no la matriz entera
            filas_h = np.unique(h["fila"])
            Eh = np.asarray(self.E[filas_h], dtype=np.float32)
            A = sp.csr_matrix((h["w"].astype(np.float32),
                               (h["qi"], np.searchsorted(filas_h, h["fila"]))), shape=(nq, len(filas_h)))
            P = normalize(A @ Eh).astype(np.float32)
        orden = np.argsort(filas_c, kind="stable")
        C = np.empty((len(filas_c), self.E.shape[1]), dtype=np.float32)
        C[orden] = self.E[filas_c[orden]]                     # lectura ordenada, resultado en orden de ci
        S = P @ C.T
        return S[tabla.column("qi").to_numpy(), tabla.column("ci").to_numpy()]


SQL_PARES = f"""
    select $t::date as lunes, p.actor_id, p.item_key, p.qi, p.ci,
        coalesce(l.label, 0)::tinyint as label, coalesce(l.gano, 0)::tinyint as gano, l.oferta_conocida_desde,
        c.abierto_hasta, c.grupo, c.codigo_entidad,
        -- actividad (perfil as-of de oro)
        ln(1 + pf.n_ofertas)::float as p_log_ofertas, ln(1 + pf.n_ofertas_365)::float as p_log_ofertas_365,
        ln(1 + pf.n_ganadas)::float as p_log_ganadas,
        case when pf.n_ofertas > 0 then pf.n_ganadas / pf.n_ofertas end::float as p_tasa_exito,
        ln(1 + pf.dias_desde_ultima)::float as p_log_dias_ultima, ln(1 + pf.antiguedad_dias)::float as p_log_antiguedad,
        ln(1 + pf.n_cubso)::float as p_log_n_cubso, ln(1 + pf.n_entidades)::float as p_log_n_entidades,
        pf.n_departamentos::float as p_n_departamentos, pf.frac_bienes::float as p_frac_bienes,
        pf.con_historial::integer::float as p_con_historial,
        -- rubro
        ln(1 + coalesce(hc.n, 0))::float as x_cubso_n, ln(1 + coalesce(hc.n_365, 0))::float as x_cubso_365,
        ln(1 + coalesce(hg.n, 0))::float as x_grupo_n, ln(1 + coalesce(hg.n_365, 0))::float as x_grupo_365,
        case when pf.n_ofertas > 0 then coalesce(hg.n, 0) / pf.n_ofertas end::float as x_grupo_share,
        ln(1 + coalesce(hg.ganadas, 0))::float as x_grupo_ganadas, ln(1 + hg.dias)::float as x_grupo_dias,
        -- entidad
        ln(1 + coalesce(he.n, 0))::float as x_entidad_n, ln(1 + coalesce(he.n_365, 0))::float as x_entidad_365,
        ln(1 + coalesce(he.ganadas, 0))::float as x_entidad_ganadas, ln(1 + he.dias)::float as x_entidad_dias,
        -- geografia
        case when pf.n_ofertas > 0 then coalesce(hd.share, 0) end::float as x_depto_share,
        case when pf.n_ofertas > 0 then coalesce(hp.share, 0) end::float as x_prov_share,
        case when pf.n_ofertas > 0 then (c.departamento = pf.departamento_principal)::integer end::float as x_depto_principal,
        (c.departamento in ('LIMA', 'CALLAO'))::integer::float as i_lima,
        -- monto
        case when c.monto_referencial_soles > 0 then ln(c.monto_referencial_soles) end::float as i_log_monto,
        case when c.monto_referencial_soles > 0 then ln(c.monto_referencial_soles) - pf.monto_log_mediana end::float as x_monto_dif,
        case when c.monto_referencial_soles > 0 and pf.monto_log_p10 is not null
             then (ln(c.monto_referencial_soles) between pf.monto_log_p10 and pf.monto_log_p90)::integer end::float as x_monto_en_rango,
        pf.monto_log_mediana::float as p_monto_mediana,
        -- item (solo lo que se ve al publicar, mas el mercado conocido en t)
        (c.objeto = 'Bien')::integer::float as i_bien, (coalesce(c.n_convocatoria, 1) > 1)::integer::float as i_reconvocatoria,
        (c.abierto_hasta - $t::date)::float as i_dias_restantes, ($t::date - c.visible_desde)::float as i_dias_visible,
        c.familia::float as i_familia,
        (pg.n / pg.items)::float as i_grupo_ofertas_item, ln(1 + coalesce(pg.proveedores, 0))::float as i_grupo_proveedores,
        (pe.n / pe.items)::float as i_entidad_ofertas_item,
        -- mype (as-of)
        (pf.mype_estado = 'acreditada')::integer::float as p_mype_acreditada,
        case pf.mype_condicion when 'MICRO' then 1 when 'PEQUEÑA' then 2 else 0 end::float as p_mype_condicion,
        (pf.mype_estado = 'no_mype_por_ventas')::integer::float as p_no_mype_ventas,
        -- popularidad: segmentada (M0) y global
        ln(1 + coalesce(ps.n, 0))::float as m0_pop, ln(1 + coalesce(pg.n, 0))::float as pop_global
    from pares p
    join cand c using (ci)
    join perfiles pf on pf.actor_id = p.actor_id and pf.lunes = $t
    left join segmento sg on sg.actor_id = p.actor_id
    left join hc on hc.actor_id = p.actor_id and hc.cubso = c.cubso
    left join hg on hg.actor_id = p.actor_id and hg.grupo = c.grupo
    left join he on he.actor_id = p.actor_id and he.codigo_entidad = c.codigo_entidad
    left join hd on hd.actor_id = p.actor_id and hd.departamento = c.departamento
    left join hp on hp.actor_id = p.actor_id and hp.provincia = c.provincia
    left join pg on pg.grupo = c.grupo
    left join pe on pe.codigo_entidad = c.codigo_entidad
    left join ps on ps.segmento = coalesce(sg.segmento, 'NACIONAL') and ps.grupo = c.grupo
    left join lab l on l.actor_id = p.actor_id and l.item_key = p.item_key
    order by p.qi, p.ci"""


def ultima_corrida(gold):
    carpeta = os.path.join(gold, "_corridas")
    return sorted(os.listdir(carpeta))[-1].removesuffix(".json")


def carpeta_features(datos=RAIZ, regla="v1"):
    return os.path.join(datos, "data", "gold", "features" if regla == "v1" else f"features_{regla}")


def main(regla="v1", solo=None, datos=RAIZ):
    t0 = time.time()
    ctx = Contexto(datos, regla)
    base = carpeta_features(datos, regla)
    meta_ruta = os.path.join(base, "_meta.json")
    meta = {"regla": regla, "features": FEATURES, "familias": FAMILIAS, "extra": EXTRA, **ctx.huella,
            "codigo_sha256": sha256(os.path.abspath(__file__))}
    previo = json.load(open(meta_ruta, encoding="utf-8")) if os.path.exists(meta_ruta) else None
    rehacer = previo != meta
    os.makedirs(base, exist_ok=True)
    # entrenamiento es por corte: una carpeta entrenamiento/corte=<c>/ por corte (dictamen E3 punto 1)
    lunes = ctx.con.execute("select distinct lunes, rol, corte from consultas order by rol, corte, lunes").fetchall()
    if solo:
        lunes = [x for x in lunes if x[0] in solo]
    filas = 0
    for k, (t, rol, corte) in enumerate(lunes):
        if rol == "entrenamiento":
            ruta = os.path.join(base, "entrenamiento", f"corte={corte}", f"lunes={t}.parquet")
        else:
            ruta = os.path.join(base, rol, f"lunes={t}.parquet")
        if os.path.exists(ruta) and not rehacer:
            continue
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        t1 = time.time()
        tabla = ctx.lunes(t, rol, corte)
        pq.write_table(tabla, ruta, compression="zstd")
        filas += tabla.num_rows
        etq = f"{rol}/{corte}" if rol == "entrenamiento" else rol
        print(f"{k + 1}/{len(lunes)} {t} {etq}: {tabla.num_rows:,} pares en {time.time() - t1:.1f} s", flush=True)
    if not solo:
        with open(meta_ruta, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"listo: {filas:,} pares nuevos en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("--regla", default="v1", choices=["v1", "v2"])
    a.add_argument("--lunes", nargs="*", type=dt.date.fromisoformat)
    x = a.parse_args()
    main(x.regla, x.lunes)
