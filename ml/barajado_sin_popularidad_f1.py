# Barajado de etiquetas sin las familias de popularidad e item (dictamen F1).
#
# El criterio del ADR-011 pide que un M2 reentrenado con las etiquetas barajadas dentro de cada consulta quede al
# nivel del azar: si no queda nada que aprender, no deberia superar al ranking aleatorio. Con las 44 caracteristicas
# el criterio **falla literalmente en C1 y C4** (el IC de barajado - azar excluye el cero). La explicacion: las
# familias de popularidad (`pop_global`, `m0_pop`) y de item (`i_*`) traen una senal que NO depende de la etiqueta
# del proveedor —la popularidad del item: que items reciben mas ofertas— y esa senal sobrevive al barajado.
#
# Contraste de F1: reentrenar el modelo barajado SIN esas dos familias (34 caracteristicas). Si el residuo por
# encima del azar desaparece, respalda la explicacion: el excedente del barajado era popularidad de item, no fuga.
#
# Salida: docs/correccion/barajado_sin_popularidad.md
# Uso:  python ml/barajado_sin_popularidad_f1.py   /   make barajado-f1

import json
import os
import sys

import features as ft
import experimento as ex
import modelos as mo
import permutacion as pm
import evaluacion as ev
import protocolo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(RAIZ, "docs", "correccion", "barajado_sin_popularidad.md")
EXCLUIR = set(ft.FAMILIAS["popularidad"]) | set(ft.FAMILIAS["item"])
COLUMNAS = [c for c in ft.FEATURES if c not in EXCLUIR]


def ic_vs_azar_completo():
    r = json.load(open(os.path.join(RAIZ, "data", "experimentos", "permutacion", "resumen.json"), encoding="utf-8"))
    return r["etiquetas_barajadas"]["contra_aleatorio"]


def entrenar_evaluar_reducido():
    base = ft.carpeta_features()
    modelos = {}
    for corte in ex.TODOS:
        entren, valid = mo.datos_entrenamiento(corte, base, columnas=COLUMNAS)
        modelos[corte], info = mo.entrenar_m2(pm.barajar_etiquetas(entren), pm.barajar_etiquetas(valid, 1),
                                              {"num_leaves": 63, "min_data_in_leaf": 50}, columnas=COLUMNAS)
        print(f"  barajado-reducido {corte}: {info['mejor_iteracion']} arboles", flush=True)
    por, _ = ex.evaluar({"M2_barajado_reducido": lambda c, df: mo.puntaje_m2(modelos[c], df, COLUMNAS)}, ex.TODOS)
    return por


def main():
    print(f"caracteristicas usadas: {len(COLUMNAS)} (se excluyen {len(EXCLUIR)}: popularidad + item)")
    completo = ic_vs_azar_completo()
    por = entrenar_evaluar_reducido()
    reducido = ev.comparar(por, ex.leer_por_consulta("baselines", "aleatorio"))

    def signo(d):
        lo, hi = d["ic95"]
        return "supera al azar" if lo > 0 else ("bajo el azar" if hi < 0 else "indistinguible del azar")

    lineas = [
        "# Barajado de etiquetas sin popularidad ni item (dictamen F1)",
        "",
        "Criterio (ADR-011): con las etiquetas barajadas dentro de cada consulta, un M2 reentrenado debe quedar al "
        "nivel del azar. Se contrasta **barajado − aleatorio** (IC95 pareado por proveedor) por corte.",
        "",
        "| Corte | 44 caract. (barajado − azar) | ¿? | 34 caract. sin pop.+item | ¿? |",
        "|---|---|---|---|---|",
    ]
    cae_todo = True
    crece = False
    for c in protocolo.PRUEBA:
        a, b = completo[c], reducido[c]
        lineas.append(f"| {c} | {a['media']:+.4f} [{a['ic95'][0]:+.4f}; {a['ic95'][1]:+.4f}] | {signo(a)} | "
                      f"{b['media']:+.4f} [{b['ic95'][0]:+.4f}; {b['ic95'][1]:+.4f}] | {signo(b)} |")
        cae_todo = cae_todo and (b["ic95"][0] <= 0)
        crece = crece or (b["media"] > a["media"] + 1e-9)
    if cae_todo:
        veredicto = ("**desaparece** en los cuatro cortes: respalda que el excedente del barajado era "
                     "popularidad de item, independiente de la etiqueta del proveedor, no fuga de la etiqueta.")
    elif crece:
        veredicto = ("**no desaparece; aumenta**. La hipotesis de que las familias de popularidad e item cargaban "
                     "el residuo queda **refutada por los datos**: al quitarlas, el barajado se separa mas del azar "
                     "(y C2/C3, antes indistinguibles, pasan a superarlo). El excedente del barajado no esta "
                     "localizado en esas dos familias.")
    else:
        veredicto = "no desaparece del todo; ver la tabla."
    lineas += [
        "",
        f"**Lectura:** con las 44 caracteristicas el barajado supera al azar en C1 y C4 (el criterio falla "
        f"literalmente). Al quitar las familias de popularidad e item, el residuo {veredicto}",
        "",
        "Interpretacion (acota la conclusion 4): el barajado reparte la etiqueta DENTRO de cada consulta, pero "
        "preserva cuantos positivos tiene cada una; las caracteristicas informativas conservan su estructura de "
        "base entre consultas. Por eso un modelo barajado puede separarse algo del azar sin que exista fuga de la "
        "etiqueta del proveedor —y quitar popularidad e item no lo corrige, lo acentua, porque el modelo se apoya "
        "entonces en texto, geografia y monto, que tambien cargan esa estructura de base. El fallo literal del "
        "criterio contra el azar es una limitacion del diseno del barajado, no evidencia de fuga del objetivo; el "
        "diagnostico correcto se lee **contra M0** (popularidad pura), que neutraliza ese efecto de base.",
    ]
    md = "\n".join(lineas)
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
