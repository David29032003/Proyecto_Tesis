# experimentos de las fases 2 y 3 (ADR-010). cada uno deja su registro en data/experimentos/<nombre>/
#
# uso: python ml/experimento.py baselines     referencias, M0 y M1 (pesos de M1 elegidos en V)
#      python ml/experimento.py m2            LightGBM: grilla en V, un modelo por corte y criterio de la fase 3
#      python ml/experimento.py ablacion      M2 sin cada familia de features (H-03)
#      python ml/experimento.py m3            dos torres y criterio del ADR-007
#      python ml/experimento.py sensibilidad  M2 con la regla de consorcios v2 (ADR-005)
#      python ml/experimento.py permutacion   prueba de fuga sobre M2 (ADR-011)
#      python ml/experimento.py diario        piloto de decision diaria en C1 (ADR-011)
#      python ml/experimento.py frio          M4 y enrutador para proveedores sin historial (ADR-011)
#      python ml/experimento.py frio_posterior   M4 partido por acreditacion remype (analisis posterior)
#      python ml/experimento.py m5           embeddings densos de texto frente a tf-idf (ADR-015)
#      python ml/experimento.py m6           BM25 como representacion lexica frente al coseno tf-idf (ADR-016)
#      python ml/experimento.py m7           reordenamiento por diversidad con MMR sobre M2 (ADR-017)
#
# lo que se elige (pesos de M1, hiperparametros de M2 y M3, el baseline B) se elige solo con el corte V.

import datetime as dt, json, os, platform, sys, time

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import evaluacion as ev  # noqa: E402
import features as ft  # noqa: E402
import frio as fri  # noqa: E402
import modelos as mo  # noqa: E402
import permutacion as pm  # noqa: E402
import protocolo  # noqa: E402
from plata import git, sha256  # noqa: E402

EXPERIMENTOS = os.path.join(RAIZ, "data", "experimentos")
TODOS = ["V"] + protocolo.PRUEBA
UMBRAL_SOLA = 0.30      # ADR-011: dos tercios de B. una feature que sola lo pase se revisa
LUNES_PERMUTADOS = 4    # lunes por corte al permutar familias; con los 13 el paso tarda cuatro veces mas


def carpeta(nombre):
    c = os.path.join(EXPERIMENTOS, nombre)
    os.makedirs(c, exist_ok=True)
    return c


def leer_lunes(t, base=None, rol="evaluacion"):
    return ev.leer_lunes(os.path.join(base or ft.carpeta_features(), rol, f"lunes={t}.parquet"))


def evaluar(modelos, cortes, base=None, rol="evaluacion"):
    # modelos: nombre -> funcion(corte, df) -> puntajes. devuelve metricas por consulta y concentracion por corte
    filas, concentracion = [], {}
    for corte in cortes:
        expo = {n: ev.Exposicion() for n in modelos}
        for t in protocolo.fechas_de(corte, rol):
            df = leer_lunes(t, base, rol)
            for nombre, f in modelos.items():
                m, top = ev.metricas_lunes(df, f(corte, df))
                m["modelo"], m["corte"], m["lunes"] = nombre, corte, pd.Timestamp(t)
                filas.append(m)
                expo[nombre].agregar(df, top)
        for n in modelos:
            concentracion.setdefault(n, {})[corte] = expo[n].resumen()
        print(f"  {corte} evaluado", flush=True)
    seg = ev.segmentos(rol)
    seg["lunes"] = pd.to_datetime(seg["lunes"])
    por = pd.concat(filas, ignore_index=True).merge(seg.drop(columns="corte"), on=["actor_id", "lunes"], how="left")
    return por, concentracion


def estado_git():
    # cambios en archivos versionados por un lado y archivos sin seguimiento (por ejemplo un pptx) por otro
    sueltos = [x[3:] for x in (git("status", "--porcelain") or "").splitlines() if x.startswith("??")]
    return {"git_commit": git("rev-parse", "HEAD"),
            "git_cambios_sin_commit": bool(git("status", "--porcelain", "--untracked-files=no")),
            "git_sin_seguimiento": sueltos}


def registro(nombre, extra, t0):
    meta_feat = json.load(open(os.path.join(ft.carpeta_features(), "_meta.json"), encoding="utf-8"))
    r = {"experimento": nombre, "fecha": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
         **estado_git(), "python": platform.python_version(), "lightgbm": lgb.__version__, "oro_run_id": meta_feat["oro"],
         "texto_sha256": meta_feat["texto_sha256"], "features_codigo_sha256": meta_feat["codigo_sha256"],
         "protocolo_sha256": sha256(os.path.join(RAIZ, "pipelines", "protocolo.py")),
         "reglas_sha256": sha256(os.path.join(RAIZ, "rules", "v1.yaml")), **extra,
         "segundos": round(time.time() - t0, 1)}
    with open(os.path.join(carpeta(nombre), "registro.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2, default=str)


def guardar(nombre, por, resumen):
    por.to_parquet(os.path.join(carpeta(nombre), "por_consulta.parquet"), index=False)
    with open(os.path.join(carpeta(nombre), "resumen.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, default=float)


def leer_por_consulta(nombre, modelo):
    por = pd.read_parquet(os.path.join(EXPERIMENTOS, nombre, "por_consulta.parquet"))
    return por[por["modelo"] == modelo].reset_index(drop=True)


def relativa_por_segmento(a, b, metrica="ndcg@10"):
    llave = ["corte", "lunes", "actor_id"]
    m = a.merge(b[llave + [metrica]], on=llave, suffixes=("", "_b"))
    m = m[m["corte"] != "V"]
    out = {}
    for s in ev.SEGMENTOS:
        for valor, d in m.groupby(s):
            base = d[f"{metrica}_b"].mean()
            out[f"{s}={valor}"] = {"a": float(d[metrica].mean()), "b": float(base),
                                   "relativa": float(d[metrica].mean() / base - 1) if base else None,
                                   "consultas": len(d)}
    return out


# ---------------------------------------------------------------- fase 2: referencias, M0 y M1

def baselines():
    t0 = time.time()
    print("1. pesos de M1 en V (36 combinaciones)")
    ndcg = {k: [] for k in range(len(mo.M1_GRILLA))}
    for t in protocolo.lunes_de_corte("V"):
        df = leer_lunes(t)
        for k, w in enumerate(mo.M1_GRILLA):
            ndcg[k].append(ev.metricas_lunes(df, mo.m1(df, w))[0]["ndcg@10"].to_numpy())
    grilla = [{"pesos": mo.M1_GRILLA[k], "ndcg@10_V": float(np.concatenate(v).mean())} for k, v in ndcg.items()]
    mejor = max(range(len(grilla)), key=lambda k: (grilla[k]["ndcg@10_V"], -k))
    w = mo.M1_GRILLA[mejor]
    print(f"   mejor: {w} ndcg@10={grilla[mejor]['ndcg@10_V']:.4f}")

    print("2. evaluacion en V y C1-C4")
    modelos = {"aleatorio": lambda c, df: mo.aleatorio(df), "popularidad_global": lambda c, df: mo.popularidad_global(df),
               "M0": lambda c, df: mo.m0(df), "M1": lambda c, df: mo.m1(df, w)}
    por, conc = evaluar(modelos, TODOS)
    v = por[por["corte"] == "V"].groupby("modelo")["ndcg@10"].mean()
    b = "M0" if v["M0"] >= v["M1"] else "M1"
    resumen = {"pesos_m1": w, "grilla_m1": grilla, "baseline_B": b, "ndcg@10_V": v.to_dict(),
               "modelos": {n: ev.resumen_modelo(por[por["modelo"] == n]) for n in modelos},
               "concentracion": conc,
               "comparaciones": {"M0_vs_aleatorio": ev.comparar(por[por["modelo"] == "M0"], por[por["modelo"] == "aleatorio"]),
                                 "M0_vs_popularidad_global": ev.comparar(por[por["modelo"] == "M0"], por[por["modelo"] == "popularidad_global"]),
                                 "M1_vs_M0": ev.comparar(por[por["modelo"] == "M1"], por[por["modelo"] == "M0"])}}
    guardar("baselines", por, resumen)
    registro("baselines", {"pesos_m1": w, "baseline_B": b}, t0)
    imprimir(resumen["modelos"])


# ---------------------------------------------------------------- fase 3: M2, criterio y ablacion

def m2():
    t0 = time.time()
    base = ft.carpeta_features()
    print("1. grilla en V")
    entren, valid = mo.datos_entrenamiento("V", base)
    grilla = []
    for params in mo.M2_GRILLA:
        modelo, info = mo.entrenar_m2(entren, valid, params)
        n = []
        for t in protocolo.lunes_de_corte("V"):
            df = leer_lunes(t)
            n.append(ev.metricas_lunes(df, mo.puntaje_m2(modelo, df))[0]["ndcg@10"].to_numpy())
        grilla.append({"params": params, "ndcg@10_V": float(np.concatenate(n).mean()), **info})
        print(f"   {params}: ndcg@10={grilla[-1]['ndcg@10_V']:.4f} ({info['mejor_iteracion']} arboles)", flush=True)
    mejor = max(range(len(grilla)), key=lambda k: (grilla[k]["ndcg@10_V"], -k))
    params = mo.M2_GRILLA[mejor]

    print("2. un modelo por corte")
    modelos, infos, importancia = {}, {}, {}
    salida = carpeta("m2")
    for corte in TODOS:
        entren, valid = mo.datos_entrenamiento(corte, base)
        modelos[corte], infos[corte] = mo.entrenar_m2(entren, valid, params)
        modelos[corte].save_model(os.path.join(salida, f"modelo_{corte}.txt"))
        importancia[corte] = dict(zip(ft.FEATURES, modelos[corte].feature_importance("gain").round(1).tolist()))
        print(f"   {corte}: {infos[corte]}", flush=True)
    por, conc = evaluar({"M2": lambda c, df: mo.puntaje_m2(modelos[c], df)}, TODOS)
    resumen = {"params": params, "grilla": grilla, "entrenamiento": infos, "importancia_gain": importancia,
               "modelos": {"M2": ev.resumen_modelo(por)}, "concentracion": conc, "criterio": criterio_m2(por)}
    guardar("m2", por, resumen)
    registro("m2", {"params": {**mo.PARAMS_M2, **params}, "entrenamiento": infos}, t0)
    imprimir(resumen["modelos"])
    print(json.dumps(resumen["criterio"]["decision"], ensure_ascii=False, indent=1))


def criterio_m2(por_m2):
    b_nombre = json.load(open(os.path.join(EXPERIMENTOS, "baselines", "resumen.json"), encoding="utf-8"))["baseline_B"]
    b = leer_por_consulta("baselines", b_nombre)
    comp = ev.comparar(por_m2, b)
    gana = [c for c in protocolo.PRUEBA if comp[c]["ic95"][0] > 0]
    seg = relativa_por_segmento(por_m2, b)
    peores = {k: v for k, v in seg.items() if v["relativa"] is not None and v["relativa"] < -0.05}
    decision = {"baseline_B": b_nombre, "cortes_que_gana_con_ic": gana, "condicion_cortes": len(gana) >= 3,
                "segmentos_con_caida_mayor_5pct": peores, "condicion_segmentos": not peores}
    decision["adopta_M2"] = decision["condicion_cortes"] and decision["condicion_segmentos"]
    return {"comparacion": comp, "segmentos": seg, "decision": decision}


def ablacion():
    t0 = time.time()
    base = ft.carpeta_features()
    res = json.load(open(os.path.join(EXPERIMENTOS, "m2", "resumen.json"), encoding="utf-8"))
    params = res["params"]
    completo = leer_por_consulta("m2", "M2")
    filas = []
    for corte in protocolo.PRUEBA:
        entren, valid = mo.datos_entrenamiento(corte, base)
        modelos = {}
        for familia, cols in ft.FAMILIAS.items():
            columnas = [c for c in ft.FEATURES if c not in cols]
            modelos[familia] = (mo.entrenar_m2(entren, valid, params, columnas)[0], columnas)
            print(f"   {corte} sin {familia}: {modelos[familia][0].best_iteration} arboles", flush=True)
        por, _ = evaluar({f"sin_{f}": (lambda c, df, m=m, cols=cols: mo.puntaje_m2(m, df, cols))
                          for f, (m, cols) in modelos.items()}, [corte])
        filas.append(por)
    por = pd.concat(filas, ignore_index=True)
    resumen = {}
    for familia in ft.FAMILIAS:
        sin = por[por["modelo"] == f"sin_{familia}"]
        resumen[familia] = {"features": ft.FAMILIAS[familia], "perdida_ndcg@10": ev.comparar(completo, sin)}
    guardar("ablacion", por, resumen)
    registro("ablacion", {"params": params}, t0)
    for familia, r in resumen.items():
        p = r["perdida_ndcg@10"]["prueba"]
        print(f"{familia:12s} perdida {p['media']:+.4f} [{p['ic95'][0]:+.4f}, {p['ic95'][1]:+.4f}] ({p['relativa']:+.1%})")


def sensibilidad():
    # ADR-005: M2 con las features de historial calculadas con la regla v2 (consorcios con peso 0.5)
    t0 = time.time()
    res = json.load(open(os.path.join(EXPERIMENTOS, "m2", "resumen.json"), encoding="utf-8"))
    base_v2 = ft.carpeta_features(regla="v2")
    modelos, infos = {}, {}
    for corte in protocolo.PRUEBA:
        entren, valid = mo.datos_entrenamiento(corte, base_v2)
        modelos[corte], infos[corte] = mo.entrenar_m2(entren, valid, res["params"])
    por, _ = evaluar({"M2_v2": lambda c, df: mo.puntaje_m2(modelos[c], df)}, protocolo.PRUEBA, base_v2)
    v1 = leer_por_consulta("m2", "M2")
    resumen = {"comparacion_v2_menos_v1": ev.comparar(por, v1), "segmentos": relativa_por_segmento(por, v1),
               "entrenamiento": infos}
    guardar("sensibilidad_v2", por, resumen)
    registro("sensibilidad_v2", {"params": res["params"]}, t0)
    print(json.dumps(resumen["comparacion_v2_menos_v1"]["prueba"], indent=1))


# ---------------------------------------------------------------- fase 3b: fuga, frecuencia y arranque en frio

def permutacion():
    # ADR-011 estudio 1: tres pruebas sobre M2 ya entrenado. ninguna elige nada ni cambia un modelo
    t0 = time.time()
    base = ft.carpeta_features()
    params = json.load(open(os.path.join(EXPERIMENTOS, "m2", "resumen.json"), encoding="utf-8"))["params"]

    print("1. etiquetas barajadas dentro de cada consulta")
    modelos, infos = {}, {}
    for corte in TODOS:
        entren, valid = mo.datos_entrenamiento(corte, base)
        # la parte de validacion tambien se baraja: si no, el early stopping miraria etiquetas de verdad
        modelos[corte], infos[corte] = mo.entrenar_m2(pm.barajar_etiquetas(entren), pm.barajar_etiquetas(valid, 1),
                                                      params)
        print(f"   {corte}: {infos[corte]['mejor_iteracion']} arboles", flush=True)
    por, _ = evaluar({"M2_barajado": lambda c, df: mo.puntaje_m2(modelos[c], df)}, TODOS)
    contra_azar = ev.comparar(por, leer_por_consulta("baselines", "aleatorio"))
    # el criterio del ADR-011 es contra el aleatorio. M0 va aparte, para ver con que se queda el modelo barajado
    # cuando ya no tiene etiquetas: si empata con M0 es que solo le quedo la popularidad del item
    barajado = {"entrenamiento": infos, "modelo": ev.resumen_modelo(por), "contra_aleatorio": contra_azar,
                "contra_M0": ev.comparar(por, leer_por_consulta("baselines", "M0")),
                "cumple_el_criterio": all(contra_azar[c]["ic95"][0] <= 0 for c in protocolo.PRUEBA)}
    print(f"   cumple el criterio: {barajado['cumple_el_criterio']}")

    print("2. una feature sola, en V")
    acum = {}
    for t in protocolo.lunes_de_corte("V"):
        df = leer_lunes(t)
        for col in ft.FEATURES:
            for signo in (1, -1):
                m = ev.metricas_lunes(df, pm.puntaje_feature(df, col, signo))[0]["ndcg@10"].to_numpy()
                acum.setdefault(col, {}).setdefault(signo, []).append(m)
    solas = sorted(({"feature": c, "signo": s, "ndcg@10_V": float(np.concatenate(v).mean())}
                    for c, d in acum.items() for s, v in d.items()), key=lambda r: -r["ndcg@10_V"])
    mejor_de = {}
    for r in solas:
        mejor_de.setdefault(r["feature"], r)
    sospechosas = [r for f, r in mejor_de.items() if f != "x_texto_cos" and r["ndcg@10_V"] >= UMBRAL_SOLA]
    print(f"   sospechosas: {[r['feature'] for r in sospechosas] or 'ninguna'}")

    print(f"3. permutar cada familia en {LUNES_PERMUTADOS} lunes por corte")
    perdida = {}
    for corte in protocolo.PRUEBA:
        m = lgb.Booster(model_file=os.path.join(EXPERIMENTOS, "m2", f"modelo_{corte}.txt"))
        lunes = protocolo.lunes_de_corte(corte)
        for t in lunes[::len(lunes) // LUNES_PERMUTADOS][:LUNES_PERMUTADOS]:
            df = leer_lunes(t)
            completo = ev.metricas_lunes(df, mo.puntaje_m2(m, df))[0]["ndcg@10"].to_numpy()
            for familia, cols in ft.FAMILIAS.items():
                d = pm.permutar(df, cols)
                perdida.setdefault(familia, []).append(
                    completo - ev.metricas_lunes(d, mo.puntaje_m2(m, d))[0]["ndcg@10"].to_numpy())
        print(f"   {corte} permutado", flush=True)
    permutada = {f: float(np.concatenate(v).mean()) for f, v in perdida.items()}
    abl = json.load(open(os.path.join(EXPERIMENTOS, "ablacion", "resumen.json"), encoding="utf-8"))
    ablada = {f: abl[f]["perdida_ndcg@10"]["prueba"]["media"] for f in ft.FAMILIAS}
    familias = {"perdida_permutada": permutada, "perdida_ablacion": ablada, "lunes_por_corte": LUNES_PERMUTADOS,
                "correlacion_de_orden": pm.correlacion_de_orden(list(permutada.values()), list(ablada.values()))}
    print(f"   correlacion con la ablacion: {familias['correlacion_de_orden']:.2f}")

    resumen = {"etiquetas_barajadas": barajado, "una_feature_sola": solas, "sospechosas": sospechosas,
               "umbral_sospecha": UMBRAL_SOLA, "familias_permutadas": familias}
    guardar("permutacion", por, resumen)
    registro("permutacion", {"params": params}, t0)


def ventana_corta(gold):
    # items que nunca estan abiertos un lunes: solo aparecen como candidatos en fechas del piloto (ADR-011)
    return f"""select item_key from read_parquet('{gold}/candidatos.parquet') where isodow(lunes) <> 1
               except select item_key from read_parquet('{gold}/candidatos.parquet') where isodow(lunes) = 1"""


def cobertura_de_ofertas(con, gold, silver, fechas):
    # de las ofertas a items abiertos en la ventana del piloto, cuales alcanza a mostrar cada frecuencia
    lista = ", ".join(f"date '{f}'" for f in fechas)
    return con.execute(f"""
        with abierto as (
            select item_key, max(isodow(lunes) = 1)::boolean as un_lunes,
                max(lunes in ({lista}))::boolean as tres_fechas
            from read_parquet('{gold}/candidatos.parquet')
            where lunes between date '{fechas[0]}' and date '{fechas[-1]}' group by 1),
        o as (
            select o.item_key from read_parquet('{silver}/ofertas.parquet') o
            join read_parquet('{silver}/items.parquet') i using (item_key)
            where o.tipo_postor = 'proveedor' and i.competitivo and i.objeto in ('Bien', 'Servicio')
              and i.abierto_hasta >= date '{fechas[0]}' and i.visible_desde <= date '{fechas[-1]}')
        select count(*) as ofertas,
            avg(coalesce(a.un_lunes, false)::integer) as cubiertas_un_lunes,
            avg(coalesce(a.tres_fechas, false)::integer) as cubiertas_tres_fechas
        from o left join abierto a using (item_key)""").df().to_dict("records")[0]


def diario():
    # ADR-011 estudio 2: las mismas M1 y M2 congeladas, con 3 fechas de decision por semana en vez de 1
    t0 = time.time()
    corte = protocolo.CORTE_PILOTO
    base = ft.carpeta_features()
    pesos = json.load(open(os.path.join(EXPERIMENTOS, "baselines", "resumen.json"), encoding="utf-8"))["pesos_m1"]
    m2 = lgb.Booster(model_file=os.path.join(EXPERIMENTOS, "m2", f"modelo_{corte}.txt"))
    por, conc = evaluar({"M1": lambda c, df: mo.m1(df, pesos), "M2": lambda c, df: mo.puntaje_m2(m2, df)},
                        [corte], base, rol="diario")

    gold = os.path.join(RAIZ, "data", "gold").replace("\\", "/")
    silver = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
    fechas = protocolo.fechas_piloto()
    con = duckdb.connect()
    con.execute("set enable_progress_bar=false")
    marcas = con.execute(f"""
        with corto as ({ventana_corta(gold)})
        select q.actor_id, q.lunes, max(x.item_key in (select item_key from corto))::boolean as positivo_corto
        from read_parquet('{gold}/consultas.parquet') q
        join read_parquet('{gold}/candidatos.parquet') k on k.lunes = q.lunes
        join read_parquet('{gold}/interacciones.parquet') x on x.actor_id = q.actor_id and x.item_key = k.item_key
            and x.nivel = 'postulo' and x.attribution_rule = 'v1'
        where q.rol = 'diario' group by 1, 2""").df()
    marcas["lunes"] = pd.to_datetime(marcas["lunes"])
    por = por.merge(marcas, on=["actor_id", "lunes"], how="left")
    por["positivo_corto"] = por["positivo_corto"].fillna(False).astype(bool)
    por["dia_lunes"] = por["lunes"].dt.weekday == 0

    resumen = {"fechas": [str(f) for f in fechas], "concentracion": conc,
               "cobertura": cobertura_de_ofertas(con, gold, silver, fechas), "por_dia": {}, "ventana_corta": {}}
    for nombre, d in por.groupby("modelo"):
        lun, otros = d[d["dia_lunes"]], d[~d["dia_lunes"]]
        resumen["por_dia"][nombre] = {"lunes": ev.bootstrap(lun["ndcg@10"], lun["actor_id"]),
                                      "otros_dias": ev.bootstrap(otros["ndcg@10"], otros["actor_id"])}
        corta, resto = d[d["positivo_corto"]], d[~d["positivo_corto"]]
        resumen["ventana_corta"][nombre] = {
            "consultas": int(len(corta)),
            "con_positivo_corto": ev.bootstrap(corta["ndcg@10"], corta["actor_id"]) if len(corta) else None,
            "resto": ev.bootstrap(resto["ndcg@10"], resto["actor_id"])}
    guardar("diario", por, resumen)
    registro("diario", {"corte": corte, "fechas": len(fechas)}, t0)
    print(json.dumps({k: resumen[k] for k in ("cobertura", "por_dia", "ventana_corta")}, indent=1, default=float))


def frio():
    # ADR-011 estudio 3: M4 para las consultas sin historial y el enrutador. se decide en C5
    t0 = time.time()
    base = ft.carpeta_features()
    params_m2 = json.load(open(os.path.join(EXPERIMENTOS, "m2", "resumen.json"), encoding="utf-8"))["params"]
    fr = fri.Frio()
    salida = carpeta("frio")

    print("1. grilla en V (2 conjuntos de entrenamiento x 4 combinaciones)")
    # la grilla solo mira las consultas sin historial, que son las unicas que M4 va a ordenar. se guardan una vez
    # porque son el 7 % de cada lunes: asi la grilla no vuelve a puntuar con M2 ocho veces
    frias_v = [fri.solo_frias(leer_lunes(t), fr, t) for t in protocolo.lunes_de_corte("V")]
    grilla = []
    for solo_frio in (False, True):
        datos = fri.datos_entrenamiento("V", base, fr, solo_frio)
        for params in fri.M4_GRILLA:
            m4, info = mo.entrenar_m2(*datos, params, fri.COLUMNAS)
            n = [ev.metricas_lunes(d, fri.puntaje_m4(m4, d))[0]["ndcg@10"].to_numpy() for d in frias_v]
            grilla.append({"entrena_con": "solo_frio" if solo_frio else "todas", "params": params,
                           "ndcg@10_V_sin_historial": float(np.concatenate(n).mean()), **info})
            print(f"   {grilla[-1]['entrena_con']} {params}: {grilla[-1]['ndcg@10_V_sin_historial']:.4f}", flush=True)
    mejor = max(range(len(grilla)), key=lambda k: (grilla[k]["ndcg@10_V_sin_historial"], -k))
    params, solo_frio = grilla[mejor]["params"], grilla[mejor]["entrena_con"] == "solo_frio"
    print(f"   elegido: {grilla[mejor]['entrena_con']} {params}")

    print("2. un modelo por corte, mas M2 en el corte de confirmacion")
    m2_corte, m4_corte, infos = {}, {}, {}
    for corte in TODOS + list(protocolo.CONFIRMACION):
        if corte in protocolo.CONFIRMACION:
            entren, valid = mo.datos_entrenamiento(corte, base)
            m2_corte[corte], infos[f"M2_{corte}"] = mo.entrenar_m2(entren, valid, params_m2)
            m2_corte[corte].save_model(os.path.join(salida, f"modelo_m2_{corte}.txt"))
        else:
            m2_corte[corte] = lgb.Booster(model_file=os.path.join(EXPERIMENTOS, "m2", f"modelo_{corte}.txt"))
        m4_corte[corte], infos[f"M4_{corte}"] = fri.entrenar(corte, base, fr, params, solo_frio)
        m4_corte[corte].save_model(os.path.join(salida, f"modelo_m4_{corte}.txt"))
        print(f"   {corte}: {infos[f'M4_{corte}']}", flush=True)

    modelos = {"M2": lambda c, df: mo.puntaje_m2(m2_corte[c], df),
               "M4": lambda c, df: fri.puntaje(m4_corte[c], m2_corte[c], df, fr)}
    print("3. corte de confirmacion")
    por_c5, conc = evaluar(modelos, list(protocolo.CONFIRMACION), base, rol="confirmacion")
    print("4. C1-C4 (exploratorio)")
    por, _ = evaluar(modelos, protocolo.PRUEBA, base)

    print("5. ablacion de las columnas nuevas")
    ablacion_frio = {}
    for col in fri.NUEVAS:
        columnas = [c for c in fri.COLUMNAS if c != col]
        m4_sin = {c: fri.entrenar(c, base, fr, params, solo_frio, columnas)[0]
                  for c in list(protocolo.CONFIRMACION)}
        sin, _ = evaluar({"M4_sin": lambda c, df, cols=columnas: fri.puntaje(
            m4_sin[c], m2_corte[c], df, fr, cols)}, list(protocolo.CONFIRMACION), base, rol="confirmacion")
        a = por_c5[por_c5["modelo"] == "M4"]
        s = sin[sin["modelo"] == "M4_sin"]
        c5 = list(protocolo.CONFIRMACION)[0]
        ablacion_frio[col] = ev.comparar(a[~a["con_historial"]], s[~s["con_historial"]])[c5]
        p = ablacion_frio[col]
        print(f"   sin {col}: perdida {p['media']:+.4f} [{p['ic95'][0]:+.4f}, {p['ic95'][1]:+.4f}]", flush=True)

    resumen = {"grilla": grilla, "entrena_con": grilla[mejor]["entrena_con"], "params": params,
               "entrenamiento": infos, "concentracion": conc, "ablacion_columnas": ablacion_frio,
               "confirmacion": criterio_m4(por_c5, list(protocolo.CONFIRMACION)[0]),
               "exploratorio": criterio_m4(por, "prueba")}
    guardar("frio", pd.concat([por_c5, por], ignore_index=True), resumen)
    registro("frio", {"params": params, "entrena_con": grilla[mejor]["entrena_con"]}, t0)
    print(json.dumps(resumen["confirmacion"]["decision"], ensure_ascii=False, indent=1))


def frio_posterior():
    # esto no estaba en el ADR-011: se mira despues de ver que el criterio no se cumplio. parte las consultas sin
    # historial segun el proveedor tenga o no una acreditacion remype anterior a su lunes, que es de donde sale
    # f_depto_remype. explica el resultado, no lo reemplaza: para usarlo como criterio habria que pre-registrarlo
    t0 = time.time()
    silver = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
    por = pd.read_parquet(os.path.join(EXPERIMENTOS, "frio", "por_consulta.parquet"))
    con = duckdb.connect()
    con.execute("set enable_progress_bar=false")
    con.register("frias", por[~por["con_historial"]])
    d = con.execute(f"""select *, exists (select 1 from read_parquet('{silver}/remype.parquet') r
                                          where r.actor_id = frias.actor_id and r.valid_from < frias.lunes) as con_remype
                        from frias""").df()
    c5 = list(protocolo.CONFIRMACION)[0]
    salida = {}
    for corte in [c5, "prueba"]:
        sel = d[d["corte"] == c5] if corte == c5 else d[d["corte"] != c5]
        for tiene, g in sel.groupby("con_remype"):
            salida[f"{corte}|remype={bool(tiene)}"] = ev.comparar(g[g["modelo"] == "M4"], g[g["modelo"] == "M2"])[corte]
    with open(os.path.join(carpeta("frio_posterior"), "resumen.json"), "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2, default=float)
    registro("frio_posterior", {"consultas_sin_historial": int(len(d) / 2)}, t0)
    for k, r in salida.items():
        print(f"{k:18s} consultas {r['n_consultas']:5d}  M4 {r['a']:.4f}  M2 {r['b']:.4f}  "
              f"dif {r['media']:+.4f} [{r['ic95'][0]:+.4f}, {r['ic95'][1]:+.4f}]")


def criterio_m4(por, corte):
    # el enrutador contra M2 solo, en las consultas sin historial y en todas
    a, b = por[por["modelo"] == "M4"], por[por["modelo"] == "M2"]
    frias = ev.comparar(a[~a["con_historial"]], b[~b["con_historial"]])[corte]
    todas = ev.comparar(a, b)[corte]
    decision = {"corte": corte, "gana_en_sin_historial": frias["ic95"][0] > 0,
                "no_baja_el_global": todas["ic95"][1] >= 0}
    decision["adopta_M4"] = decision["gana_en_sin_historial"] and decision["no_baja_el_global"]
    out = {"sin_historial": frias, "todas_las_consultas": todas, "decision": decision}
    if corte in protocolo.CONFIRMACION:
        # C5 se mira por segunda vez desde que el padron SUNAT da la region (ADR-014): se reporta el
        # intervalo corregido por multiplicidad al lado del que pide el ADR-011
        llave = ["corte", "lunes", "actor_id"]
        fa, fb = a[~a["con_historial"]], b[~b["con_historial"]]
        m = fa[llave + ["ndcg@10"]].merge(fb[llave + ["ndcg@10"]], on=llave, suffixes=("_a", "_b"))
        out["sin_historial_multiplicidad"] = ev.bootstrap_niveles(
            m["ndcg@10_a"] - m["ndcg@10_b"], m["actor_id"], niveles=(0.95, 0.975, 0.99))
    return out


# ---------------------------------------------------------------- ADR-015: M5, embeddings densos de texto

def columnas_m5():
    # M5a suma la columna densa a las 44 de M2; M5b reemplaza la de tf-idf por la densa
    emb = ft.EXTRA[0]
    return {"M5a": ft.FEATURES + [emb],
            "M5b": [emb if c == "x_texto_cos" else c for c in ft.FEATURES]}


def columnas_m6():
    # M6a suma la columna BM25 a las 44 de M2; M6b reemplaza la de coseno tf-idf por la de BM25 (ADR-016)
    bm = "x_bm25"
    return {"M6a": ft.FEATURES + [bm],
            "M6b": [bm if c == "x_texto_cos" else c for c in ft.FEATURES]}


def m5():
    # ADR-015: no se corre grilla nueva. se usan los hiperparametros que M2 eligio en V, porque ajustar la
    # grilla para M5 y no para M2 sesgaria la comparacion a favor de M5
    t0 = time.time()
    base = ft.carpeta_features()
    meta = json.load(open(os.path.join(base, "_meta.json"), encoding="utf-8"))
    if ft.EXTRA[0] not in meta.get("extra", []):
        sys.exit(f"ERROR: las features no traen {ft.EXTRA[0]}. correr make embeddings y make features")
    params = json.load(open(os.path.join(EXPERIMENTOS, "m2", "resumen.json"), encoding="utf-8"))["params"]
    cols = columnas_m5()
    print(f"params de M2: {params}")

    print("1. un modelo por corte y por variante")
    modelos, infos, importancia = {}, {}, {}
    salida = carpeta("m5")
    for corte in TODOS:
        entren, valid = mo.datos_entrenamiento(corte, base, columnas=ft.FEATURES + ft.EXTRA)
        for nombre, columnas in cols.items():
            m, info = mo.entrenar_m2(entren, valid, params, columnas)
            m.save_model(os.path.join(salida, f"modelo_{nombre}_{corte}.txt"))
            modelos[(nombre, corte)] = m
            infos[f"{nombre}_{corte}"] = info
            importancia[f"{nombre}_{corte}"] = dict(zip(columnas, m.feature_importance("gain").round(1).tolist()))
            print(f"   {nombre} {corte}: {info['mejor_iteracion']} arboles", flush=True)

    print("2. evaluacion en V y C1-C4")
    por, conc = evaluar({n: (lambda c, df, n=n, co=cols[n]: mo.puntaje_m2(modelos[(n, c)], df, co))
                         for n in cols}, TODOS)

    # cuanto de la ganancia se lleva cada representacion de texto dentro de M5a
    reparto = {}
    for corte in protocolo.PRUEBA:
        g = importancia[f"M5a_{corte}"]
        total = sum(g.values()) or 1
        reparto[corte] = {c: round(100 * g.get(c, 0) / total, 2) for c in ("x_texto_cos", "x_emb_cos")}

    resumen = {"params": params, "columnas": cols, "entrenamiento": infos, "importancia_gain": importancia,
               "reparto_texto_pct": reparto, "concentracion": conc,
               "modelos": {n: ev.resumen_modelo(por[por["modelo"] == n]) for n in cols},
               "criterio": {n: criterio_m5(por[por["modelo"] == n], n) for n in cols},
               "emb": json.load(open(os.path.join(RAIZ, "data", "gold", "embeddings", "meta.json"),
                                     encoding="utf-8"))}
    guardar("m5", por, resumen)
    registro("m5", {"params": params, "columnas": cols}, t0)
    imprimir(resumen["modelos"])
    for n in cols:
        print(f"{n}: " + json.dumps(resumen["criterio"][n]["decision"], ensure_ascii=False))
    print("\nreparto de la ganancia dentro de M5a (% del total):")
    for corte, r in reparto.items():
        print(f"  {corte}: x_texto_cos={r['x_texto_cos']}%  x_emb_cos={r['x_emb_cos']}%")


def criterio_m5(por_m5, nombre):
    # mismo criterio del ADR-007 que se le aplico a M3, porque M5 ocupa esa casilla
    m2 = leer_por_consulta("m2", "M2")
    comp = ev.comparar(por_m5, m2)
    cortes = [c for c in protocolo.PRUEBA if comp[c]["relativa"] is not None and comp[c]["relativa"] >= 0.05]
    seg = relativa_por_segmento(por_m5, m2)
    frios = seg.get("con_historial=False", {}).get("relativa")
    decision = {"variante": nombre, "cortes_con_5pct_o_mas": cortes, "condicion_cortes": len(cortes) >= 3,
                "ic95_prueba": comp["prueba"]["ic95"], "condicion_ic": comp["prueba"]["ic95"][0] > 0,
                "relativa_sin_historial": frios, "condicion_sin_historial": frios is not None and frios >= -0.05}
    decision["adopta"] = all(decision[k] for k in ["condicion_cortes", "condicion_ic", "condicion_sin_historial"])
    return {"comparacion": comp, "segmentos": seg, "decision": decision}


def correlacion_texto():
    # correlacion de Pearson entre las tres representaciones de texto sobre los pares de C1-C4 (ADR-016).
    # dice si x_bm25, x_texto_cos y x_emb_cos miden lo mismo o cosas distintas
    base = ft.carpeta_features()
    cols = ["x_texto_cos", "x_emb_cos", "x_bm25"]
    lunes = sorted({t for c in protocolo.PRUEBA for t in protocolo.lunes_de_corte(c)})
    partes = []
    for t in lunes:
        ruta = os.path.join(base, "evaluacion", f"lunes={t}.parquet")
        if os.path.exists(ruta):
            partes.append(pd.read_parquet(ruta, columns=cols))
    d = pd.concat(partes, ignore_index=True).dropna()
    r = d.corr(method="pearson")
    return {"pares": int(len(d)),
            "tfidf_bm25": round(float(r.loc["x_texto_cos", "x_bm25"]), 3),
            "tfidf_emb": round(float(r.loc["x_texto_cos", "x_emb_cos"]), 3),
            "bm25_emb": round(float(r.loc["x_bm25", "x_emb_cos"]), 3)}


def m6():
    # ADR-016: BM25 como representacion lexica. mismo molde que m5(), con los hiperparametros de M2 (sin grilla nueva)
    t0 = time.time()
    base = ft.carpeta_features()
    meta = json.load(open(os.path.join(base, "_meta.json"), encoding="utf-8"))
    if "x_bm25" not in meta.get("extra", []):
        sys.exit("ERROR: las features no traen x_bm25. correr make texto y make features")
    params = json.load(open(os.path.join(EXPERIMENTOS, "m2", "resumen.json"), encoding="utf-8"))["params"]
    cols = columnas_m6()
    print(f"params de M2: {params}")

    print("1. un modelo por corte y por variante")
    modelos, infos, importancia = {}, {}, {}
    salida = carpeta("m6")
    for corte in TODOS:
        entren, valid = mo.datos_entrenamiento(corte, base, columnas=ft.FEATURES + ["x_bm25"])
        for nombre, columnas in cols.items():
            m, info = mo.entrenar_m2(entren, valid, params, columnas)
            m.save_model(os.path.join(salida, f"modelo_{nombre}_{corte}.txt"))
            modelos[(nombre, corte)] = m
            infos[f"{nombre}_{corte}"] = info
            importancia[f"{nombre}_{corte}"] = dict(zip(columnas, m.feature_importance("gain").round(1).tolist()))
            print(f"   {nombre} {corte}: {info['mejor_iteracion']} arboles", flush=True)

    print("2. evaluacion en V y C1-C4")
    por, conc = evaluar({n: (lambda c, df, n=n, co=cols[n]: mo.puntaje_m2(modelos[(n, c)], df, co))
                         for n in cols}, TODOS)

    # cuanto de la ganancia se lleva cada representacion de texto dentro de M6a
    reparto = {}
    for corte in protocolo.PRUEBA:
        g = importancia[f"M6a_{corte}"]
        total = sum(g.values()) or 1
        reparto[corte] = {c: round(100 * g.get(c, 0) / total, 2) for c in ("x_texto_cos", "x_bm25")}

    print("3. correlacion entre las tres representaciones de texto")
    corr = correlacion_texto()
    print(f"   tf-idf~bm25={corr['tfidf_bm25']}  tf-idf~emb={corr['tfidf_emb']}  bm25~emb={corr['bm25_emb']}")

    resumen = {"params": params, "columnas": cols, "entrenamiento": infos, "importancia_gain": importancia,
               "reparto_texto_pct": reparto, "correlacion_texto": corr, "concentracion": conc,
               "modelos": {n: ev.resumen_modelo(por[por["modelo"] == n]) for n in cols},
               "criterio": {n: criterio_m5(por[por["modelo"] == n], n) for n in cols},
               "bm25": {k: meta_texto()[k] for k in ("bm25_k1", "bm25_b", "bm25_avgdl")}}
    guardar("m6", por, resumen)
    registro("m6", {"params": params, "columnas": cols}, t0)
    imprimir(resumen["modelos"])
    for n in cols:
        print(f"{n}: " + json.dumps(resumen["criterio"][n]["decision"], ensure_ascii=False))


def meta_texto():
    return json.load(open(os.path.join(RAIZ, "data", "gold", "texto", "meta.json"), encoding="utf-8"))


def m7():
    # ADR-017: reordenamiento por diversidad con MMR sobre el orden de M2. no entrena nada: lee los modelos de M2
    # ya guardados y la matriz tf-idf, y barre lam. no se le aplica el criterio de +5 % (MMR solo puede bajar NDCG):
    # se mide el canje relevancia-diversidad
    import mmr
    t0 = time.time()
    m2mods = {c: lgb.Booster(model_file=os.path.join(EXPERIMENTOS, "m2", f"modelo_{c}.txt")) for c in protocolo.PRUEBA}
    Xn, fila_de = mmr.cargar_texto()

    def puntaje(corte, df, lam):
        s = mo.puntaje_m2(m2mods[corte], df)
        Smat = ev.matriz(df, s)
        Xc = mmr.vectores_candidatos(df, Xn, fila_de)
        return mmr.reordenar(Smat, Xc, lam).ravel()

    print("1. evaluacion de M2 reordenado, barriendo lambda")
    por, conc = evaluar({f"MMR_{lam}": (lambda c, df, lam=lam: puntaje(c, df, lam)) for lam in mmr.LAMBDAS},
                        protocolo.PRUEBA)

    print("2. canje relevancia-diversidad")
    m2 = leer_por_consulta("m2", "M2")
    canje, mejor = {}, None
    for lam in mmr.LAMBDAS:
        nombre = f"MMR_{lam}"
        comp = ev.comparar(por[por["modelo"] == nombre], m2)
        div = {m: round(float(np.mean([conc[nombre][c][m] for c in protocolo.PRUEBA])), 4)
               for m in ("diversidad@10", "cobertura@10", "gini_items@10", "novedad@10")}
        caidas = {c: comp[c]["relativa"] for c in protocolo.PRUEBA}
        ok = all(v is not None and v > -0.05 for v in caidas.values())   # cae menos de 5 % en los cuatro cortes
        canje[nombre] = {"lambda": lam, "ndcg@10": comp["prueba"]["a"], "ndcg@10_m2": comp["prueba"]["b"],
                         "relativa_prueba": comp["prueba"]["relativa"], "ic95_prueba": comp["prueba"]["ic95"],
                         "caida_por_corte": caidas, "dentro_de_5pct": ok, **div}
        if ok and lam < 1.0:
            mejor = nombre     # el lam mas agresivo (ultimo del barrido) que se mantiene dentro del 5 %
        print(f"   lam={lam}: ndcg@10={comp['prueba']['a']:.4f} ({comp['prueba']['relativa']*100:+.1f}%)  "
              f"diversidad={div['diversidad@10']}  cobertura={div['cobertura@10']}  dentro_5pct={ok}", flush=True)

    resumen = {"lambdas": mmr.LAMBDAS, "cabeza": mmr.CABEZA, "profundidad": mmr.PROFUNDIDAD,
               "canje": canje, "mejor_dentro_de_5pct": mejor, "concentracion": conc,
               "modelos": {n: ev.resumen_modelo(por[por["modelo"] == n]) for n in por["modelo"].unique()}}
    guardar("m7", por, resumen)
    registro("m7", {"lambdas": mmr.LAMBDAS}, t0)
    print(f"\nmejor lambda dentro del 5 % de caida: {mejor or 'ninguno'}")


def imprimir(modelos):
    for n, r in modelos.items():
        linea = "  ".join(f"{c}={r[c]['ndcg@10']['media']:.4f}" for c in TODOS if c in r)
        print(f"{n:20s} ndcg@10  {linea}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pasos = {"baselines": baselines, "m2": m2, "ablacion": ablacion, "sensibilidad": sensibilidad,
             "permutacion": permutacion, "diario": diario, "frio": frio,
             "frio_posterior": frio_posterior, "m5": m5, "m6": m6, "m7": m7}
    if len(sys.argv) > 1 and sys.argv[1] == "m3":
        import dos_torres
        dos_torres.main()
    else:
        pasos[sys.argv[1]]()
