# M4: ranker para los proveedores sin historial (ADR-011, estudio 3)
#
# un proveedor que nunca oferto no tiene perfil ni historial, asi que de sus 44 features solo quedan las del item
# y las de MYPE: M2 le saca 0.012 de ndcg@10, casi lo mismo que el azar. M4 entrena solo con lo que si existe en
# ese caso y agrega dos columnas que se calculan aca, sin tocar las features de las fases 2 y 3:
#
#   f_tipo_ruc      1 si el ruc es de persona juridica (20), 0 si es natural (10)
#   f_depto_remype  1 si el departamento del item es el de la acreditacion remype mas reciente anterior a t;
#                   nulo si el proveedor no tiene acreditacion conocida en t
#
# no usa m0_pop: su segmento es el departamento principal del historial, asi que valdria una cosa al entrenar
# (proveedores con historial) y otra al servir (siempre 'NACIONAL').
#
# el enrutador manda a M4 solo las consultas sin historial as-of t; las demas las sigue ordenando M2.

import os, sys

import duckdb
import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import modelos as mo  # noqa: E402

# features del item y de MYPE que existen sin historial
BASE = ["i_bien", "i_reconvocatoria", "i_dias_restantes", "i_dias_visible", "i_familia", "i_grupo_ofertas_item",
        "i_grupo_proveedores", "i_entidad_ofertas_item", "i_lima", "i_log_monto", "pop_global",
        "p_mype_acreditada", "p_mype_condicion", "p_no_mype_ventas"]
NUEVAS = ["f_tipo_ruc", "f_depto_remype"]
COLUMNAS = BASE + NUEVAS

M4_GRILLA = [{"num_leaves": a, "min_data_in_leaf": b} for a in (15, 31) for b in (50, 200)]


class Frio:
    # las tres tablas chicas que hacen falta para las columnas nuevas; se cargan una vez para todos los lunes
    def __init__(self, datos=RAIZ):
        silver = os.path.join(datos, "data", "silver").replace("\\", "/")
        self.con = duckdb.connect()
        self.con.execute("set enable_progress_bar=false")
        self.con.execute(f"create table idep as select item_key, departamento from read_parquet('{silver}/items.parquet')")
        self.con.execute(f"""create table rm as select actor_id, departamento, valid_from
                             from read_parquet('{silver}/remype.parquet')""")
        self.con.execute(f"create table ac as select actor_id, tipo_ruc from read_parquet('{silver}/actores.parquet')")

    def agregar(self, df, t):
        # mismas filas y mismo orden que df, con las dos columnas nuevas pegadas al final
        d = df[["actor_id", "item_key"]].reset_index(drop=True)
        d["fila"] = np.arange(len(d), dtype=np.int64)
        self.con.register("d", d)
        nuevas = self.con.execute("""
            with r as (select actor_id, arg_max(departamento, valid_from) as depto from rm
                       where valid_from < $t::date group by 1)
            select (ac.tipo_ruc = '20')::integer::float as f_tipo_ruc,
                (idep.departamento = r.depto)::integer::float as f_depto_remype
            from d left join ac on ac.actor_id = d.actor_id
                left join idep on idep.item_key = d.item_key
                left join r on r.actor_id = d.actor_id
            order by d.fila""", {"t": t}).df()
        return df.assign(**{c: nuevas[c].to_numpy() for c in NUEVAS})

    def por_lunes(self, df):
        # para los datos de entrenamiento, que traen muchos lunes juntos. cada grupo_q cae en un solo lunes,
        # asi que agrupar por lunes no parte ningun grupo de lambdarank
        partes = [self.agregar(d, t.date()) for t, d in df.groupby("lunes", sort=False)]
        return pd.concat(partes, ignore_index=True)


def sin_historial(df):
    # una consulta es fria si el proveedor no tenia ninguna oferta conocida en t
    return df["p_con_historial"].to_numpy() == 0


def solo_frias(df, frio, t):
    # las consultas sin historial de un lunes, renumeradas: siguen siendo todas ellas contra todos los candidatos,
    # asi que las metricas se calculan igual que con el lunes completo
    d = df[sin_historial(df)].copy()
    d["qi"] = pd.factorize(d["qi"])[0]
    return frio.agregar(d, t)


def datos_entrenamiento(corte, carpeta, frio, solo_frio):
    entren, valid = mo.datos_entrenamiento(corte, carpeta, BASE, llaves=("actor_id", "item_key", "p_con_historial"))
    if solo_frio:
        entren, valid = entren[sin_historial(entren)], valid[sin_historial(valid)]
    return frio.por_lunes(entren), frio.por_lunes(valid)


def entrenar(corte, carpeta, frio, params, solo_frio):
    entren, valid = datos_entrenamiento(corte, carpeta, frio, solo_frio)
    modelo, info = mo.entrenar_m2(entren, valid, params, COLUMNAS)
    info["entrena_con"] = "solo_frio" if solo_frio else "todas"
    return modelo, info


def puntaje_m4(m4, d):
    return m4.predict(d[COLUMNAS], num_iteration=m4.best_iteration or None)


def puntaje(m4, m2, df, frio):
    # enrutador: M4 ordena las consultas sin historial y M2 el resto. como cada consulta cae entera de un lado,
    # que los dos puntajes no esten en la misma escala no cambia ningun ranking
    s = mo.puntaje_m2(m2, df)
    frias = sin_historial(df)
    if frias.any():
        s[frias] = puntaje_m4(m4, frio.agregar(df[frias], df["lunes"].iloc[0]))
    return s
