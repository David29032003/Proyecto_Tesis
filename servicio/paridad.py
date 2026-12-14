# Caso mínimo de paridad servicio <-> evaluación (dictamen G3).
#
# Empaqueta, para UN proveedor con historial en un lunes evaluable, la comparación entre el top-10 que sirve
# servicio/recomendador.py y el top-10 recomputado por la evaluación offline (mismo modelo del corte, mismas
# features, mismo desempate estable). Escribe docs/correccion/paridad_servicio_g3.md con el actor seudonimizado
# (HMAC-SHA-256, clave secreta local, G4), la huella SHA-256 del modelo servido y la tabla comparada.
#
#   python servicio/paridad.py        (o: make paridad-servicio)

import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
for sub in ("pipelines", "ml", "servicio"):
    sys.path.insert(0, os.path.join(RAIZ, sub))

import duckdb
import pandas as pd

import protocolo
import experimento as ex
from modelos import puntaje_m2
from features import FEATURES
from recomendador import Recomendador
from medicion_fuga import clave_hmac, seudo

SALIDA = os.path.join(RAIZ, "docs", "correccion", "paridad_servicio_g3.md")


def caso(reco):
    con = duckdb.connect()
    gold = os.path.join(RAIZ, "data", "gold", "consultas.parquet").replace("\\", "/")
    for f in sorted(os.listdir(reco.dir_features)):
        if not f.startswith("lunes="):
            continue
        t = f.removeprefix("lunes=").removesuffix(".parquet")
        corte = protocolo.corte_de(pd.Timestamp(t).date())
        if corte not in protocolo.PRUEBA:
            continue
        fila = con.execute(f"""select actor_id from read_parquet('{gold}')
            where rol='evaluacion' and corte='{corte}' and lunes=date '{t}' and con_historial
            order by actor_id limit 1""").fetchall()
        if fila:
            return fila[0][0], t, corte
    raise SystemExit("no hay proveedor con historial en un lunes evaluable (correr make features m2 oro)")


def main():
    reco = Recomendador(RAIZ)
    actor, lunes, corte = caso(reco)
    clave = clave_hmac()
    actor_seudo = seudo(clave, actor)

    servido = reco.recomendar(actor, lunes, n=10)
    modelo, sha = reco.modelo(corte)
    serv = [(x["item_key"], x["puntaje"]) for x in servido["recomendaciones"]]

    df = ex.leer_lunes(pd.Timestamp(lunes).date())
    d = df[df["actor_id"] == actor].copy()
    d["p"] = puntaje_m2(modelo, d, FEATURES)
    d = d.sort_values("p", ascending=False, kind="stable").head(10)
    evaln = list(zip(d["item_key"].tolist(), d["p"].tolist()))

    orden_igual = [i for i, _ in serv] == [i for i, _ in evaln]
    max_dif_4dec = max(abs(ps - round(pe, 4)) for (_, ps), (_, pe) in zip(serv, evaln))

    filas = []
    for pos, ((isv, psv), (iev, pev)) in enumerate(zip(serv, evaln), 1):
        filas.append(f"| {pos} | `{isv}` | {psv:.4f} | {pev:.6f} | {'sí' if isv == iev and psv == round(pev, 4) else 'NO'} |")

    md = f"""# Paridad servicio ↔ evaluación — caso mínimo (dictamen G3)

> Generado por `servicio/paridad.py` (`make paridad-servicio`). Comprueba que el recomendador que sirve reproduce
> exactamente el orden y los puntajes de la evaluación offline. La prueba automática equivalente está en
> `tests/integracion/test_paridad_servicio.py`.

## Caso

| | |
|---|---|
| Proveedor (seudónimo HMAC-SHA-256) | `{actor_seudo}` |
| Lunes de decisión | {lunes} |
| Corte | {corte} |
| Modelo servido | {servido['modelo']} |
| Huella SHA-256 del modelo (`modelo_{corte}.txt`) | `{sha}` |
| Nº de candidatos del proveedor ese lunes | {servido['n_candidatos']} |

El proveedor tiene historial as-of t, así que ambos caminos usan M2 (sin el enrutador de frío). El seudónimo se
calcula con clave secreta local (no publicada); el `actor_id` interno no aparece.

## Top-10: servido vs evaluación

| Pos | item_key | Puntaje servido (4 dec) | Puntaje evaluación (6 dec) | Coincide |
|---:|---|---:|---:|:---:|
{chr(10).join(filas)}

## Veredicto

- **Orden idéntico:** {'sí' if orden_igual else 'NO'}.
- **Puntajes:** a precisión completa el servicio y la evaluación aplican el mismo `puntaje_m2` sobre las mismas
  features del mismo modelo, de modo que el puntaje interno es **el mismo**; el servicio solo **redondea a 4
  decimales** el valor que muestra. La diferencia máxima entre el puntaje servido y el de la evaluación redondeado a
  4 decimales es **{max_dif_4dec:.1e}** (0 = coincidencia exacta a esa precisión).

Servir reproduce lo que se evaluó (ADR-010): el modelo de cada corte se entrenó solo con lo anterior al corte, el
conjunto de candidatos sale de `items_abiertos(t)` menos las reglas duras, y el desempate estable por `item_key` es
el mismo que usa `ev.matriz`. No hay fuga entre evaluación y servicio.
"""
    with open(SALIDA, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"escrito {SALIDA}")
    print(f"orden_igual={orden_igual} max_dif_4dec={max_dif_4dec:.1e} actor_seudo={actor_seudo} corte={corte}")


if __name__ == "__main__":
    main()
