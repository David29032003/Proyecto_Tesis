# tablas de resultados de las fases 2 y 3 a partir de data/experimentos/*/resumen.json
#
# uso: python ml/reporte.py
#
# escribe docs/fase2/resultados.md y docs/fase3/resultados.md. no calcula nada nuevo: solo da formato a lo que
# dejaron los experimentos, asi que se puede regenerar cuando se quiera.

import json, os, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP = os.path.join(RAIZ, "data", "experimentos")
CORTES = ["V", "C1", "C2", "C3", "C4", "prueba"]
NOMBRE_CORTE = {"prueba": "C1–C4"}


def leer(nombre):
    ruta = os.path.join(EXP, nombre, "resumen.json")
    return json.load(open(ruta, encoding="utf-8")) if os.path.exists(ruta) else None


def registro(nombre):
    ruta = os.path.join(EXP, nombre, "registro.json")
    return json.load(open(ruta, encoding="utf-8")) if os.path.exists(ruta) else {}


def ic(r, dec=3, pct=False):
    f = (lambda x: f"{x:+.1%}") if pct else (lambda x: f"{x:.{dec}f}")
    return f"{f(r['media'])} [{f(r['ic95'][0])}, {f(r['ic95'][1])}]"


def tabla(cab, filas):
    out = ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    out += ["| " + " | ".join(str(x) for x in f) + " |" for f in filas]
    return "\n".join(out)


def por_corte(modelos, metrica="ndcg@10"):
    filas = []
    for nombre, r in modelos.items():
        filas.append([nombre] + [f"{r[c][metrica]['media']:.4f}" if c in r else "" for c in CORTES])
    return tabla(["Modelo"] + [NOMBRE_CORTE.get(c, c) for c in CORTES], filas)


def metricas_prueba(modelos):
    ms = ["ndcg@10", "precision@10", "recall@10", "hitrate@10", "map@10", "ndcg_gano@10", "ndcg@5", "ndcg@20"]
    filas = [[n] + [f"{r['prueba'][m]['media']:.4f}" for m in ms] for n, r in modelos.items()]
    return tabla(["Modelo"] + ms, filas)


def comparacion(comp, titulo_a, titulo_b):
    filas = []
    for c in CORTES:
        if c in comp:
            r = comp[c]
            filas.append([NOMBRE_CORTE.get(c, c), f"{r['a']:.4f}", f"{r['b']:.4f}",
                          f"{r['media']:+.4f} [{r['ic95'][0]:+.4f}, {r['ic95'][1]:+.4f}]",
                          f"{r['relativa']:+.1%}" if r["relativa"] is not None else "", r["n_consultas"]])
    return tabla(["Corte", titulo_a, titulo_b, "Diferencia [IC 95 %]", "Relativa", "Consultas"], filas)


def segmentos(modelos):
    claves = list(next(iter(modelos.values()))["segmentos_prueba"])
    filas = []
    for k in claves:
        r0 = next(iter(modelos.values()))["segmentos_prueba"][k]
        filas.append([k, r0["n_consultas"]] + [f"{m['segmentos_prueba'][k]['media']:.4f}" for m in modelos.values()])
    return tabla(["Segmento", "Consultas"] + list(modelos), filas)


def concentracion(conc):
    ms = ["cobertura@10", "gini_items@10", "gini_entidades@10", "top1pct_items@10", "diversidad@10", "novedad@10"]
    filas = []
    for n, por in conc.items():
        prueba = [v for c, v in por.items() if c != "V"]
        filas.append([n] + [f"{sum(p[m] for p in prueba) / len(prueba):.3f}" for m in ms])
    return tabla(["Modelo"] + ms, filas)


def fase2():
    b = leer("baselines")
    if not b:
        return
    reg = registro("baselines")
    texto = [
        "# Fase 2: resultados de las referencias, M0 y M1",
        "",
        f"Generado con `make reporte` a partir de `data/experimentos/baselines/` (commit `{str(reg.get('git_commit'))[:7]}`, oro `{reg.get('oro_run_id')}`). Protocolo: ADR-010.",
        "",
        "## NDCG@10 por corte",
        "",
        "V es el corte de validación; C1–C4 son los de prueba, y la última columna los junta.",
        "",
        por_corte(b["modelos"]),
        "",
        f"- Pesos de M1 elegidos en V: `{b['pesos_m1']}`.",
        f"- Baseline B para la Fase 3 (el mejor de M0 y M1 en V): **{b['baseline_B']}**.",
        "",
        "## Todas las métricas (C1–C4 juntos)",
        "",
        metricas_prueba(b["modelos"]),
        "",
        "## Comparaciones pareadas (NDCG@10, intervalo bootstrap por proveedor)",
        "",
        "M0 frente a aleatorio:",
        "",
        comparacion(b["comparaciones"]["M0_vs_aleatorio"], "M0", "aleatorio"),
        "",
        "M0 frente a popularidad global:",
        "",
        comparacion(b["comparaciones"]["M0_vs_popularidad_global"], "M0", "pop. global"),
        "",
        "M1 frente a M0:",
        "",
        comparacion(b["comparaciones"]["M1_vs_M0"], "M1", "M0"),
        "",
        "## NDCG@10 por segmento (C1–C4)",
        "",
        segmentos(b["modelos"]),
        "",
        "## Cobertura y concentración del top-10 (promedio de C1–C4)",
        "",
        concentracion(b["concentracion"]),
        "",
    ]
    escribir("fase2", texto)


def fase3():
    m2 = leer("m2")
    if not m2:
        return
    b = leer("baselines")
    reg = registro("m2")
    dec = m2["criterio"]["decision"]
    texto = [
        "# Fase 3: resultados de M2, ablación y M3",
        "",
        f"Generado con `make reporte` (commit `{str(reg.get('git_commit'))[:7]}`, oro `{reg.get('oro_run_id')}`). Protocolo y criterios: ADR-010.",
        "",
        "## M2: LightGBM con LambdaRank",
        "",
        "Grilla en V:",
        "",
        tabla(["Parámetros", "NDCG@10 en V", "Árboles"],
              [[f"`{g['params']}`", f"{g['ndcg@10_V']:.4f}", g["mejor_iteracion"]] for g in m2["grilla"]]),
        "",
        f"Elegido: `{m2['params']}`.",
        "",
        "Entrenamiento por corte:",
        "",
        tabla(["Corte", "Consultas", "Filas", "Positivos", "Árboles"],
              [[c, i["consultas"], i["filas"], i["positivos"], i["mejor_iteracion"]] for c, i in m2["entrenamiento"].items()]),
        "",
        "### Criterio de la Fase 3 (M2 frente a B)",
        "",
        comparacion(m2["criterio"]["comparacion"], "M2", dec["baseline_B"]),
        "",
        f"- Cortes de prueba donde M2 gana con el intervalo por encima de 0: {', '.join(dec['cortes_que_gana_con_ic']) or 'ninguno'} → condición de cortes: **{'cumple' if dec['condicion_cortes'] else 'no cumple'}**.",
        f"- Segmentos con caída mayor a 5 %: {', '.join(dec['segmentos_con_caida_mayor_5pct']) or 'ninguno'} → condición de segmentos: **{'cumple' if dec['condicion_segmentos'] else 'no cumple'}**.",
        f"- Decisión: **{'se adopta M2' if dec['adopta_M2'] else 'no se adopta M2'}**.",
        "",
        "Por segmento (C1–C4):",
        "",
        tabla(["Segmento", "Consultas", "M2", dec["baseline_B"], "Relativa"],
              [[k, v["consultas"], f"{v['a']:.4f}", f"{v['b']:.4f}", f"{v['relativa']:+.1%}"] for k, v in m2["criterio"]["segmentos"].items()]),
        "",
        "Todas las métricas (C1–C4 juntos):",
        "",
        metricas_prueba({"M2": m2["modelos"]["M2"], dec["baseline_B"]: b["modelos"][dec["baseline_B"]]}),
        "",
        "Cobertura y concentración del top-10 (promedio de C1–C4):",
        "",
        concentracion({"M2": m2["concentracion"]["M2"], dec["baseline_B"]: b["concentracion"][dec["baseline_B"]]}),
        "",
        "Importancia (ganancia promedio en C1–C4, las 15 primeras):",
        "",
    ]
    imp = {}
    for c in ["C1", "C2", "C3", "C4"]:
        total = sum(m2["importancia_gain"][c].values())
        for f, v in m2["importancia_gain"][c].items():
            imp[f] = imp.get(f, 0) + v / total / 4
    texto += [tabla(["Feature", "Parte de la ganancia"], [[f"`{f}`", f"{v:.1%}"] for f, v in
                                                          sorted(imp.items(), key=lambda x: -x[1])[:15]]), ""]
    ab = leer("ablacion")
    if ab:
        filas = []
        for fam, r in sorted(ab.items(), key=lambda x: -x[1]["perdida_ndcg@10"]["prueba"]["media"]):
            p = r["perdida_ndcg@10"]
            filas.append([fam, len(r["features"]), f"{p['prueba']['media']:+.4f} [{p['prueba']['ic95'][0]:+.4f}, {p['prueba']['ic95'][1]:+.4f}]",
                          f"{p['prueba']['relativa']:+.1%}"] + [f"{p[c]['media']:+.4f}" for c in ["C1", "C2", "C3", "C4"]])
        texto += ["## Ablación (H-03)", "",
                  "Pérdida de NDCG@10 al quitar cada familia (M2 completo menos M2 sin la familia). Positivo = la familia ayuda.", "",
                  tabla(["Familia", "Features", "Pérdida C1–C4 [IC 95 %]", "Relativa", "C1", "C2", "C3", "C4"], filas), ""]
    m3 = leer("m3")
    if m3:
        d3 = m3["criterio"]["decision"]
        texto += ["## M3: dos torres", "", "Grilla en V:", "",
                  tabla(["Parámetros", "NDCG@10 en V"], [[f"`{g['params']}`", f"{g['ndcg@10_V']:.4f}"] for g in m3["grilla"]]), "",
                  f"Elegido: `{m3['params']}`.", "", "### Criterio del ADR-007 (M3 frente a M2)", "",
                  comparacion(m3["criterio"]["comparacion"], "M3", "M2"), "",
                  f"- Cortes con mejora de 5 % o más: {', '.join(d3['cortes_con_5pct_o_mas']) or 'ninguno'} → **{'cumple' if d3['condicion_cortes'] else 'no cumple'}**.",
                  f"- Intervalo de la diferencia en C1–C4: [{d3['ic95_prueba'][0]:+.4f}, {d3['ic95_prueba'][1]:+.4f}] → **{'cumple' if d3['condicion_ic'] else 'no cumple'}**.",
                  f"- Cambio en proveedores sin historial: {d3['relativa_sin_historial']:+.1%} → **{'cumple' if d3['condicion_sin_historial'] else 'no cumple'}**.",
                  f"- Decisión: **{'se adopta M3' if d3['adopta_M3'] else 'no se adopta M3; se queda M2'}**.", "",
                  "Cobertura y concentración del top-10 (promedio de C1–C4):", "",
                  concentracion({"M3": m3["concentracion"]["M3"], "M2": m2["concentracion"]["M2"]}), ""]
    sv = leer("sensibilidad_v2")
    if sv:
        texto += ["## Sensibilidad de consorcios (ADR-005)", "",
                  "M2 con el historial calculado con la regla v2 (lo hecho en consorcio cuenta con peso 0.5) frente a M2 con la regla v1:", "",
                  comparacion(sv["comparacion_v2_menos_v1"], "M2 v2", "M2 v1"), ""]
    escribir("fase3", texto)


def escribir(fase, lineas):
    carpeta = os.path.join(RAIZ, "docs", fase)
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, "resultados.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    print(f"docs/{fase}/resultados.md")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fase2()
    fase3()
