# experimentos de las fases 2 y 3 (ADR-010). cada uno deja su registro en data/experimentos/<nombre>/
#
# uso: python ml/experimento.py baselines     referencias, M0 y M1 (pesos de M1 elegidos en V)
#      python ml/experimento.py m2            LightGBM: grilla en V, un modelo por corte y criterio de la fase 3
#      python ml/experimento.py ablacion      M2 sin cada familia de features (H-03)
#      python ml/experimento.py m3            dos torres y criterio del ADR-007
#      python ml/experimento.py sensibilidad  M2 con la regla de consorcios v2 (ADR-005)
#
# lo que se elige (pesos de M1, hiperparametros de M2 y M3, el baseline B) se elige solo con el corte V.

import datetime as dt, json, os, platform, sys, time

import lightgbm as lgb
import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
import evaluacion as ev  # noqa: E402
import features as ft  # noqa: E402
import modelos as mo  # noqa: E402
import protocolo  # noqa: E402
from plata import git, sha256  # noqa: E402

EXPERIMENTOS = os.path.join(RAIZ, "data", "experimentos")
TODOS = ["V"] + protocolo.PRUEBA


def carpeta(nombre):
    c = os.path.join(EXPERIMENTOS, nombre)
    os.makedirs(c, exist_ok=True)
    return c


def leer_lunes(t, base=None):
    return ev.leer_lunes(os.path.join(base or ft.carpeta_features(), "evaluacion", f"lunes={t}.parquet"))


def evaluar(modelos, cortes, base=None):
    # modelos: nombre -> funcion(corte, df) -> puntajes. devuelve metricas por consulta y concentracion por corte
    filas, concentracion = [], {}
    for corte in cortes:
        expo = {n: ev.Exposicion() for n in modelos}
        for t in protocolo.lunes_de_corte(corte):
            df = leer_lunes(t, base)
            for nombre, f in modelos.items():
                m, top = ev.metricas_lunes(df, f(corte, df))
                m["modelo"], m["corte"], m["lunes"] = nombre, corte, pd.Timestamp(t)
                filas.append(m)
                expo[nombre].agregar(df, top)
        for n in modelos:
            concentracion.setdefault(n, {})[corte] = expo[n].resumen()
        print(f"  {corte} evaluado", flush=True)
    seg = ev.segmentos()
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


def imprimir(modelos):
    for n, r in modelos.items():
        linea = "  ".join(f"{c}={r[c]['ndcg@10']['media']:.4f}" for c in TODOS if c in r)
        print(f"{n:20s} ndcg@10  {linea}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pasos = {"baselines": baselines, "m2": m2, "ablacion": ablacion, "sensibilidad": sensibilidad}
    if len(sys.argv) > 1 and sys.argv[1] == "m3":
        import dos_torres
        dos_torres.main()
    else:
        pasos[sys.argv[1]]()
