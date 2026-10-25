# constantes del protocolo de evaluacion (docs/adr/ADR-010-protocolo-evaluacion.md).
# las usan pipelines/oro.py y ml/. si algo cambia aca, cambia el protocolo: hay que actualizar el ADR.

import datetime as dt

# primer lunes evaluado de cada corte. V es validacion; C1-C4 son prueba
CORTES = {"V": dt.date(2025, 3, 3), "C1": dt.date(2025, 6, 2), "C2": dt.date(2025, 9, 1),
          "C3": dt.date(2025, 12, 1), "C4": dt.date(2026, 3, 2)}
PRUEBA = ["C1", "C2", "C3", "C4"]
SEMANAS_CORTE = 13
SEMANAS_ENTRENAMIENTO = 104
SEMANAS_EMBARGO_ENTRENAMIENTO = 6
ULTIMO_LUNES_EVALUADO = dt.date(2026, 5, 25)   # embargo final: nada desde el 2026-06-01

# el texto (tf-idf) y los grupos de rubro se ajustan con items visibles antes de esta fecha
INICIO_PRIMER_CORTE = CORTES["V"]

CONSULTAS_EVALUACION = 500      # por lunes
CONSULTAS_ENTRENAMIENTO = 200   # por lunes
NEGATIVOS_ENTRENAMIENTO = 100   # por consulta de entrenamiento

# valor de la UIT por anio (soles, MEF), para la regla de exclusion de 1 700 UIT del ADR-002
UIT = {2019: 4200, 2020: 4300, 2021: 4400, 2022: 4600, 2023: 4950, 2024: 5150, 2025: 5350, 2026: 5500}
UIT_TOPE_MYPE = 1700


def semanas(desde, n):
    return [desde + dt.timedelta(weeks=k) for k in range(n)]


def lunes_de_corte(corte):
    return semanas(CORTES[corte], SEMANAS_CORTE)


def lunes_de_entrenamiento(corte):
    c = CORTES[corte]
    desde = c - dt.timedelta(weeks=SEMANAS_ENTRENAMIENTO)
    return semanas(desde, SEMANAS_ENTRENAMIENTO - SEMANAS_EMBARGO_ENTRENAMIENTO + 1)


def lunes_evaluados():
    return sorted({t for c in CORTES for t in lunes_de_corte(c)})


def lunes_entrenamiento_todos():
    return sorted({t for c in CORTES for t in lunes_de_entrenamiento(c)})


def corte_de(t):
    for c in CORTES:
        if t in lunes_de_corte(c):
            return c
    return None
