# tablas de resultados de las fases 2, 3 y 3b a partir de data/experimentos/*/resumen.json
#
# uso: python ml/reporte.py
#
# escribe docs/fase2, docs/fase3 y docs/fase3b/resultados.md. no calcula nada nuevo: solo da formato a lo que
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


def comparacion(comp, titulo_a, titulo_b, cortes=None):
    filas = []
    for c in cortes or CORTES:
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


def fase3b():
    pe, di, fr = leer("permutacion"), leer("diario"), leer("frio")
    if not (pe or di or fr):
        return
    reg = registro(next(n for n, x in [("permutacion", pe), ("diario", di), ("frio", fr)] if x))
    texto = [
        "# Fase 3b: prueba de fuga, decisión diaria y arranque en frío",
        "",
        f"Generado con `make reporte` (commit `{str(reg.get('git_commit'))[:7]}`, oro `{reg.get('oro_run_id')}`). Pre-registro: ADR-011.",
        "",
    ]
    if pe:
        bar = pe["etiquetas_barajadas"]
        solas = pe["una_feature_sola"]
        fam = pe["familias_permutadas"]
        real = leer("m2")["modelos"]["M2"]["prueba"]["ndcg@10"]["media"]
        queda = bar["modelo"]["prueba"]["ndcg@10"]["media"]
        mejor_de = {}
        for r in solas:
            mejor_de.setdefault(r["feature"], r)
        texto += [
            "## Estudio 1: prueba de permutación sobre M2",
            "",
            "### 1.1 Etiquetas barajadas",
            "",
            "Se baraja qué candidato lleva el 1 dentro de cada consulta de entrenamiento y se reentrena M2 con los mismos hiperparámetros. Si quedara por encima del azar, alguna feature traería la etiqueta adentro.",
            "",
            comparacion(bar["contra_aleatorio"], "M2 barajado", "aleatorio"),
            "",
            f"- M2 de verdad saca {real:.4f} en C1–C4, así que con las etiquetas barajadas se queda en el {queda / real:.1%} de su valor.",
            f"- Cortes de prueba donde el barajado gana al azar con el intervalo por encima de 0: {', '.join(c for c in ['C1', 'C2', 'C3', 'C4'] if bar['contra_aleatorio'][c]['ic95'][0] > 0) or 'ninguno'} → criterio del ADR-011: **{'cumple' if bar['cumple_el_criterio'] else 'no cumple'}**.",
            f"- Contra M0, que solo mira popularidad: {ic(bar['contra_M0']['prueba'], 4)}. Es la comparación que dice con qué se queda el modelo cuando le sacan las etiquetas; no estaba en el pre-registro.",
            "- Árboles que usó cada corte con etiquetas barajadas: "
            + ", ".join(f"{c} {i['mejor_iteracion']}" for c, i in bar["entrenamiento"].items()) + ".",
            "",
            "### 1.2 Una feature sola",
            "",
            f"NDCG@10 en V ordenando con una sola feature, en la dirección que más le conviene. El umbral de revisión es {pe['umbral_sospecha']:.2f}.",
            "",
            tabla(["Feature", "Dirección", "NDCG@10 en V"],
                  [[f"`{r['feature']}`", "mayor primero" if r["signo"] == 1 else "menor primero", f"{r['ndcg@10_V']:.4f}"]
                   for r in sorted(mejor_de.values(), key=lambda r: -r["ndcg@10_V"])[:12]]),
            "",
            f"- Features distintas de `x_texto_cos` que pasan el umbral: {', '.join('`' + r['feature'] + '`' for r in pe['sospechosas']) or 'ninguna'}.",
            "",
            "### 1.3 Permutar cada familia",
            "",
            f"Se baraja cada familia entre las filas del lunes y se vuelve a puntuar con el M2 ya entrenado, en {fam['lunes_por_corte']} lunes de cada corte. No reentrena nada, así que mide algo distinto que la ablación.",
            "",
            tabla(["Familia", "Pérdida al permutar", "Pérdida en la ablación"],
                  [[f, f"{fam['perdida_permutada'][f]:+.4f}", f"{fam['perdida_ablacion'][f]:+.4f}"]
                   for f in sorted(fam["perdida_permutada"], key=lambda f: -fam["perdida_permutada"][f])]),
            "",
            f"- Correlación de orden (Spearman) entre las dos columnas: **{fam['correlacion_de_orden']:.2f}**.",
            "",
        ]
    if di:
        cob = di["cobertura"]
        texto += [
            "## Estudio 2: piloto de decisión diaria",
            "",
            f"Corte C1 con {len(di['fechas'])} fechas de decisión (el lunes más 2 días por semana) en vez de 13. Se evalúan los mismos M1 y M2 ya congelados, sin reentrenar.",
            "",
            "### 2.1 Cobertura de las ofertas",
            "",
            tabla(["Frecuencia", "Ofertas alcanzadas"],
                  [["Un lunes por semana", f"{cob['cubiertas_un_lunes']:.1%}"],
                   ["Tres fechas por semana", f"{cob['cubiertas_tres_fechas']:.1%}"]]),
            "",
            f"Sobre {int(cob['ofertas']):,} ofertas a ítems abiertos en la ventana del piloto.".replace(",", " "),
            "",
            "### 2.2 NDCG@10 según el día de la decisión",
            "",
            tabla(["Modelo", "Fechas lunes", "Otras fechas"],
                  [[n, ic(r["lunes"], 4), ic(r["otros_dias"], 4)] for n, r in di["por_dia"].items()]),
            "",
            "### 2.3 Consultas con un positivo de ventana corta",
            "",
            "Son las consultas en que el proveedor ofertó a un ítem que nunca está abierto un lunes, es decir el que la frecuencia semanal no llega a mostrar nunca.",
            "",
            tabla(["Modelo", "Consultas", "Con positivo de ventana corta", "Resto"],
                  [[n, r["consultas"], ic(r["con_positivo_corto"], 4) if r["con_positivo_corto"] else "",
                    ic(r["resto"], 4)] for n, r in di["ventana_corta"].items()]),
            "",
        ]
    if fr:
        conf, expl = fr["confirmacion"], fr["exploratorio"]
        d = conf["decision"]
        texto += [
            "## Estudio 3: M4, arranque en frío",
            "",
            "Grilla en V, medida solo en las consultas sin historial:",
            "",
            tabla(["Entrena con", "Parámetros", "NDCG@10 en V sin historial", "Consultas", "Árboles"],
                  [[g["entrena_con"], f"`{g['params']}`", f"{g['ndcg@10_V_sin_historial']:.4f}", g["consultas"],
                    g["mejor_iteracion"]] for g in fr["grilla"]]),
            "",
            f"Elegido: entrena con **{fr['entrena_con']}**, `{fr['params']}`.",
            "",
            f"### Criterio del ADR-011 (se decide en {d['corte']})",
            "",
            "El enrutador manda las consultas sin historial a M4 y el resto a M2. Las etiquetas de este corte están incompletas, así que solo sirve para comparar los dos modelos sobre las mismas consultas.",
            "",
            comparacion({d["corte"]: conf["sin_historial"]}, "M4", "M2", [d["corte"]]),
            "",
            "Y sobre todas las consultas del corte, para ver que el enrutador no rompa nada:",
            "",
            comparacion({d["corte"]: conf["todas_las_consultas"]}, "enrutador", "M2", [d["corte"]]),
            "",
            f"- Gana en las consultas sin historial con el intervalo por encima de 0: **{'cumple' if d['gana_en_sin_historial'] else 'no cumple'}**.",
            f"- No baja el NDCG@10 global: **{'cumple' if d['no_baja_el_global'] else 'no cumple'}**.",
            f"- Decisión: **{'se adopta el enrutador M2 + M4' if d['adopta_M4'] else 'no se adopta M4; se queda M2 solo'}**.",
            "",
            "### C1–C4 (exploratorio)",
            "",
            "No deciden nada: la feature `f_depto_remype` se diseñó mirando una estadística descriptiva de estos mismos cortes (ADR-011).",
            "",
            comparacion({"prueba": expl["sin_historial"]}, "M4", "M2", ["prueba"]),
            "",
            comparacion({"prueba": expl["todas_las_consultas"]}, "enrutador", "M2", ["prueba"]),
            "",
        ]
        post = leer("frio_posterior")
        if post:
            texto += [
                "### Partido por acreditación REMYPE (análisis posterior)",
                "",
                "No estaba en el ADR-011: se mira después de ver que el criterio no se cumplió. `f_depto_remype` solo existe para los proveedores con acreditación anterior a su lunes, así que la pregunta es qué pasa en cada lado.",
                "",
                tabla(["Corte", "Con REMYPE", "Consultas", "M4", "M2", "Diferencia [IC 95 %]"],
                      [[NOMBRE_CORTE.get(k.split("|")[0], k.split("|")[0]),
                        "sí" if k.endswith("True") else "no", r["n_consultas"], f"{r['a']:.4f}", f"{r['b']:.4f}",
                        f"{r['media']:+.4f} [{r['ic95'][0]:+.4f}, {r['ic95'][1]:+.4f}]"] for k, r in post.items()]),
                "",
            ]
    escribir("fase3b", texto)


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
    fase3b()
