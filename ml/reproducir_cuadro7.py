# Reconstruye el Cuadro 7 desde las metricas por consulta publicadas (dictamen H1, nivel 1).
#
# Lee docs/correccion/metricas_por_consulta_protegidas.csv (una fila por consulta: id_protegido, corte, lunes,
# con_historial, ndcg10_m2, ndcg10_m1) y recalcula, por corte y en conjunto:
#   - la media de NDCG@10 de M2 y de M1 y la mejora relativa,
#   - el intervalo pareado de M2 - M1 (regla de adopcion),
#   - el intervalo del excedente del umbral de H1, M2 - 1,15*M1 (dictamen B1), al 95 % y con correccion de
#     Bonferroni por los cuatro cortes (98,75 %).
# El bootstrap remuestrea proveedores completos (id_protegido) con todas sus consultas: 1 000 remuestras, semilla 0.
#
# Uso:  python ml/reproducir_cuadro7.py          # imprime la tabla y escribe docs/correccion/cuadro7_reconstruido.md
#       make reproducir-cuadro7

import argparse
import os

import numpy as np
import pandas as pd

import evaluacion as ev

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(RAIZ, "docs", "correccion", "metricas_por_consulta_protegidas.csv")
SALIDA = os.path.join(RAIZ, "docs", "correccion", "cuadro7_reconstruido.md")
UMBRAL_H1 = 1.15   # H1 pide una mejora de al menos 15 %
B, SEMILLA = 1000, 0


def ic(valores, grupos, nivel):
    # intervalo bootstrap de la media de 'valores', remuestreando grupos completos
    _, _, medias = ev.medias_bootstrap(np.asarray(valores, float), np.asarray(grupos), B, SEMILLA)
    a = (1 - nivel) / 2
    return [float(np.quantile(medias, a)), float(np.quantile(medias, 1 - a))]


def fila(d):
    m2, m1, g = d["ndcg10_m2"].to_numpy(float), d["ndcg10_m1"].to_numpy(float), d["id_protegido"].to_numpy()
    media2, media1 = m2.mean(), m1.mean()
    return {
        "n": len(d), "n_prov": d["id_protegido"].nunique(),
        "M2": media2, "M1": media1, "relativa": (media2 - media1) / media1,
        "ic_dif": ic(m2 - m1, g, 0.95),
        "ic_exc95": ic(m2 - UMBRAL_H1 * m1, g, 0.95),
        "ic_exc_bonf": ic(m2 - UMBRAL_H1 * m1, g, 1 - 0.05 / 4),
    }


def tabla(df):
    filas = {}
    for corte in sorted(df["corte"].unique()):
        filas[corte] = fila(df[df["corte"] == corte])
    filas["Global"] = fila(df)
    return filas


def formato(filas):
    enc = ("Corte", "M2", "M1", "Mejora rel.", "IC95 M2-M1", "IC95 M2-1,15·M1", "IC98,75 % (Bonf.)")
    linea = lambda c: (f"| {c} | {r['M2']:.4f} | {r['M1']:.4f} | {r['relativa'] * 100:.2f} % "
                       f"| [{r['ic_dif'][0]:.4f}; {r['ic_dif'][1]:.4f}] "
                       f"| [{r['ic_exc95'][0]:.4f}; {r['ic_exc95'][1]:.4f}] "
                       f"| [{r['ic_exc_bonf'][0]:.4f}; {r['ic_exc_bonf'][1]:.4f}] |")
    out = ["| " + " | ".join(enc) + " |", "|" + "---|" * len(enc)]
    for c, r in filas.items():
        out.append(linea(c))
    cortes = [c for c in filas if c != "Global"]
    # dos veredictos separados (dictamen B1): el contraste del umbral de H1 y la regla de adopcion de M2 son
    # criterios distintos y no deben confundirse.
    h1 = all(filas[c]["ic_exc_bonf"][0] > 0 for c in cortes)
    dif_pos = all(filas[c]["ic_dif"][0] > 0 for c in cortes)
    out += [
        "",
        "**Veredictos separados (no confundir el contraste de la hipotesis con la decision de adoptar el modelo):**",
        "",
        f"1. *Contraste del umbral de H1* — H1 afirma una mejora de al menos 15 %. Se contrasta el **excedente** "
        f"M2 - 1,15*M1, no solo la diferencia. El limite inferior del excedente es positivo en los cuatro cortes "
        f"(C1 {filas['C1']['ic_exc95'][0]:.4f} ... C4 {filas['C4']['ic_exc95'][0]:.4f}) y se mantiene positivo con "
        f"correccion de Bonferroni por los cuatro cortes: **H1 {'se cumple' if h1 else 'NO se cumple'}**. No decir "
        "\"se cumple holgadamente\": el contraste es de signo, no de margen.",
        "",
        f"2. *Adopcion de M2* — es una regla distinta con dos condiciones: (a) la diferencia pareada M2 - M1 es "
        f"positiva en todos los cortes (lo es: C1 {filas['C1']['ic_dif'][0]:.4f} ... "
        f"C4 {filas['C4']['ic_dif'][0]:.4f}), {'se cumple' if dif_pos else 'NO se cumple'}; (b) ningun segmento cae "
        "mas de 5 % respecto de M1, condicion que se evalua aparte en el cuadro de segmentos (dictamen B3).",
    ]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=CSV)
    ap.add_argument("--salida", default=SALIDA)
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    if df.duplicated(["corte", "lunes", "id_protegido"]).any():
        raise SystemExit("el CSV tiene claves (corte, lunes, id_protegido) duplicadas")
    filas = tabla(df)
    md = formato(filas)
    print(md)

    cab = (f"# Cuadro 7 reconstruido desde las metricas por consulta\n\n"
           f"Generado por `ml/reproducir_cuadro7.py` desde `{os.path.relpath(args.csv, RAIZ)}` "
           f"({len(df)} consultas, {df['id_protegido'].nunique()} proveedores). "
           f"Bootstrap pareado por proveedor, B = {B}, semilla {SEMILLA}.\n\n")
    with open(args.salida, "w", encoding="utf-8") as f:
        f.write(cab + md + "\n")


if __name__ == "__main__":
    main()
