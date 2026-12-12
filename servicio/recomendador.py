# recomendador que sirve: carga los modelos adoptados y ordena los candidatos de un lunes para un proveedor.
#
# el modelo servido es M2 con la regla v1, el mismo de la evaluacion. para un lunes se usa el modelo de su corte
# (entrenado solo con lo anterior al corte, ADR-010): asi servir reproduce exactamente lo que se evaluo, sin fuga.
#
# desde el ADR-014 M4 tambien esta adoptado, asi que aca va el mismo enrutador que se evaluo: las consultas de
# proveedores sin historial as-of t las ordena M4 y el resto M2. Si el proveedor declaro su region en el
# onboarding, esa region entra como f_depto_declarado y gana sobre la del padron, porque es mas reciente.
#
# la region declarada llega por parametro desde servicio/api.py y no se lee de servicio.duckdb: la API ya tiene
# esa base abierta para escritura y el lock de duckdb es por proceso.

import functools, os, sys

import duckdb
import lightgbm as lgb
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import protocolo  # noqa: E402
import frio as fri  # noqa: E402
from plata import sha256  # noqa: E402
from modelos import puntaje_m2  # noqa: E402
from features import FEATURES  # noqa: E402

# columnas del item que se le muestran al proveedor; ninguna es una etiqueta ni un resultado del proceso
COLS_ITEM = ["descripcion_item", "descripcion_proceso", "cubso_descripcion", "tipo_proceso",
             "entidad_ruc", "departamento", "provincia", "monto_referencial_soles", "moneda",
             "fecha_convocatoria", "fecha_presentacion", "abierto_hasta", "codigo_convocatoria", "n_item"]


class Recomendador:
    def __init__(self, raiz=RAIZ):
        self.raiz = raiz
        self.dir_features = os.path.join(raiz, "data", "gold", "features", "evaluacion")
        self.items = os.path.join(raiz, "data", "silver", "items.parquet").replace("\\", "/")
        self.dir_m2 = os.path.join(raiz, "data", "experimentos", "m2")
        self.dir_m4 = os.path.join(raiz, "data", "experimentos", "frio")
        self._frio = None
        self._m4_desfasado = None

    @functools.lru_cache(maxsize=8)
    def modelo(self, corte):
        ruta = os.path.join(self.dir_m2, f"modelo_{corte}.txt")
        return lgb.Booster(model_file=ruta), sha256(ruta)

    @functools.lru_cache(maxsize=8)
    def modelo_frio(self, corte):
        # M4 del corte (ADR-014). None si no se corrio make frio, o si el modelo guardado no coincide con las
        # columnas que calcula ml/frio.py: eso pasa cuando se cambian las columnas y no se vuelve a entrenar.
        # Ahi se sirve M2, que siempre es valido, en vez de reventar con un error de forma de LightGBM
        ruta = os.path.join(self.dir_m4, f"modelo_m4_{corte}.txt")
        if not os.path.exists(ruta):
            return None, None
        m = lgb.Booster(model_file=ruta)
        if list(m.feature_name()) != list(fri.COLUMNAS):
            self._m4_desfasado = (f"modelo_m4_{corte}.txt tiene {m.num_feature()} columnas y ml/frio.py "
                                  f"calcula {len(fri.COLUMNAS)}: correr make frio")
            return None, None
        return m, sha256(ruta)

    def frio(self):
        # las tablas de region y popularidad por departamento; se arman una vez por proceso
        if self._frio is None:
            self._frio = fri.Frio(self.raiz, servicio_db=False)
        return self._frio

    def version(self):
        # huella de los modelos servidos, para el registro de exposicion (H-07, H-10)
        v = {"modelo": "M2", "regla": "v1", "shas": {c: self.modelo(c)[1] for c in protocolo.PRUEBA}}
        shas4 = {c: s for c in protocolo.PRUEBA if (s := self.modelo_frio(c)[1])}
        if shas4:
            v.update({"modelo": "M2+M4", "enrutador": "sin historial as-of t -> M4", "shas_m4": shas4})
        elif self._m4_desfasado:
            # queda en el registro de exposicion, para que se vea por que no se sirvio M4 (H-07)
            v["m4_no_servido"] = self._m4_desfasado
        return v

    def lunes_disponibles(self):
        return sorted(f.removeprefix("lunes=").removesuffix(".parquet")
                      for f in os.listdir(self.dir_features) if f.startswith("lunes="))

    def _features_lunes(self, lunes):
        ruta = os.path.join(self.dir_features, f"lunes={lunes}.parquet")
        if not os.path.exists(ruta):
            raise ValueError(f"no hay candidatos evaluables para el lunes {lunes}")
        return pq.read_table(ruta).to_pandas(date_as_object=False)

    def recomendar(self, actor_id, lunes, n=10, region=None, region_desde=None):
        # ordena los candidatos del proveedor ese lunes y devuelve el top-n. el conjunto de candidatos ya salio
        # de items_abiertos(t) menos las reglas duras (ADR-006), as-of t.
        # region/region_desde: lo que el proveedor declaro en el onboarding, si declaro algo
        corte = protocolo.corte_de(pq_fecha(lunes))
        if corte is None:
            raise ValueError(f"el lunes {lunes} no pertenece a ningun corte evaluable")
        df = self._features_lunes(lunes)
        df = df[df["actor_id"] == actor_id].copy()
        if df.empty:
            return {"actor_id": actor_id, "lunes": lunes, "corte": corte,
                    "con_candidatos": False, "n_candidatos": 0, "recomendaciones": []}
        n_candidatos = len(df)
        modelo, _ = self.modelo(corte)
        m4, _ = self.modelo_frio(corte)
        frias = fri.sin_historial(df)
        if m4 is not None and frias.any():
            # mismo enrutador que se evaluo en el ADR-014
            f = self.frio()
            if region:
                f.region_declarada(actor_id, region, region_desde or pq_fecha(lunes))
            df["puntaje"] = fri.puntaje(m4, modelo, df, f)
            modelo_usado = "M4" if frias.all() else "M2+M4"
        else:
            df["puntaje"] = puntaje_m2(modelo, df, FEATURES)
            modelo_usado = "M2"
        # orden estable: el df viene en orden de item_key (como los candidatos de la evaluacion), asi que un sort
        # estable desempata igual que ev.matriz/argsort (dictamen E3 punto 7): servir y evaluar dan el mismo orden
        df = df.sort_values("puntaje", ascending=False, kind="stable").head(n).reset_index(drop=True)
        detalle = self._detalle_items(df["item_key"].tolist())
        reco = []
        for pos, fila in df.iterrows():
            d = detalle.get(fila["item_key"], {})
            reco.append({"posicion": int(pos + 1), "item_key": fila["item_key"],
                         "puntaje": round(float(fila["puntaje"]), 4), **d})
        return {"actor_id": actor_id, "lunes": lunes, "corte": corte, "modelo": modelo_usado,
                "con_candidatos": True, "n_candidatos": int(n_candidatos), "recomendaciones": reco}

    def _detalle_items(self, item_keys):
        if not item_keys:
            return {}
        cols = ", ".join(["item_key"] + COLS_ITEM)
        con = duckdb.connect()
        try:
            filas = con.execute(
                f"select {cols} from read_parquet('{self.items}') where item_key in "
                f"({','.join('?' for _ in item_keys)})", item_keys).to_arrow_table().to_pylist()
        finally:
            con.close()
        return {f.pop("item_key"): f for f in filas}


def pq_fecha(lunes):
    import datetime as dt
    return dt.date.fromisoformat(lunes) if isinstance(lunes, str) else lunes
