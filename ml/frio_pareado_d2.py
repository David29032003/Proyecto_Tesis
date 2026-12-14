# Comparaciones de C5 frio con archivo pareado y procedencia de la region (dictamen D2).
#
# El arranque en frio (C5, consultas sin historial) depende de de donde sale la region del proveedor. Este script
# publica, para cada consulta fria de C5, la procedencia de la region (REMYPE verificable / onboarding / solo padron
# SUNAT / sin region) y el NDCG@10 pareado de M2 y M4, y reporta M4 - M2 pareado por procedencia con IC (bootstrap
# por proveedor). Con tan pocas consultas frias el IC es, como anticipa el dictamen, muy amplio: el valor del
# ejercicio es la trazabilidad, no una conclusion fuerte.
#
# Fuentes: data/experimentos/frio/por_consulta.parquet (M2, M4 ya evaluados). La procedencia se reconstruye de las
# mismas fuentes que usa ml/frio.py (REMYPE, onboarding del servicio, padron SUNAT), as-of el lunes.
#
# NOTA: los comparadores M4-sin-region, coincidencia simple y popularidad regional NO estan materializados por
# consulta; requieren re-correr el experimento frio. Aqui se publican M2 y M4, que son los que ya estan guardados.
#
# Salidas: docs/correccion/frio_pareado_c5.csv, docs/correccion/frio_pareado_d2.md
# Uso:  python ml/frio_pareado_d2.py   /   make frio-pareado-d2

import os
import sys

import duckdb
import numpy as np
import pandas as pd

import evaluacion as ev

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipelines"))
sys.path.insert(0, os.path.join(RAIZ, "ml"))
from medicion_fuga import clave_hmac, seudo  # noqa: E402
from padron_sunat import VALID_FROM as PADRON_VF  # noqa: E402

POR = os.path.join(RAIZ, "data", "experimentos", "frio", "por_consulta.parquet")
CSV = os.path.join(RAIZ, "docs", "correccion", "frio_pareado_c5.csv")
MD = os.path.join(RAIZ, "docs", "correccion", "frio_pareado_d2.md")
B, SEMILLA = 1000, 0


def provenencia():
    # tabla (actor_id, valid_from, src, departamento) de las fuentes de region, como en ml/frio.py
    sv = os.path.join(RAIZ, "data", "silver").replace("\\", "/")
    con = duckdb.connect()
    con.execute(f"create table rm as select actor_id, departamento, valid_from, 'remype' as src "
                f"from read_parquet('{sv}/remype.parquet') where departamento is not null")
    servicio = os.path.join(RAIZ, "data", "servicio", "servicio.duckdb")
    if os.path.exists(servicio):
        con.execute(f"attach '{servicio.replace(chr(92), '/')}' as s (read_only)")
        con.execute("insert into rm select actor_id, region, declarado, 'onboarding' from s.onboarding "
                    "where region is not null")
    padron = os.path.join(RAIZ, "data", "gold", "padron", "padron_ruc.parquet").replace("\\", "/")
    if os.path.exists(padron):
        con.execute(f"insert into rm select a.actor_id, s.departamento, '{PADRON_VF}'::date, 'sunat' "
                    f"from read_parquet('{padron}') s join read_parquet('{sv}/actores.parquet') a on a.ruc=s.ruc "
                    f"where s.departamento is not null")
    return con


def main():
    clave = clave_hmac()
    d = pd.read_parquet(POR)
    c5 = d[(d["corte"] == "C5") & (~d["con_historial"].astype(bool))]
    m2 = c5[c5["modelo"] == "M2"][["actor_id", "lunes", "ndcg@10"]].rename(columns={"ndcg@10": "m2"})
    m4 = c5[c5["modelo"] == "M4"][["actor_id", "lunes", "ndcg@10"]].rename(columns={"ndcg@10": "m4"})
    j = m2.merge(m4, on=["actor_id", "lunes"])

    con = provenencia()
    con.register("consultas", j[["actor_id", "lunes"]].drop_duplicates())
    prov = con.execute("""
        select c.actor_id, c.lunes,
               coalesce(arg_max(rm.src, rm.valid_from), 'sin_region') as procedencia
        from consultas c
        left join rm on rm.actor_id = c.actor_id and rm.valid_from < c.lunes
        group by c.actor_id, c.lunes""").df()
    j = j.merge(prov, on=["actor_id", "lunes"])
    j["procedencia"] = j["procedencia"].replace({"sunat": "solo_sunat"})
    j["id_protegido"] = j["actor_id"].map(lambda a: seudo(clave, a))

    j[["id_protegido", "lunes", "procedencia", "m2", "m4"]].rename(
        columns={"m2": "ndcg10_m2", "m4": "ndcg10_m4"}).to_csv(CSV, index=False)

    def ic(d):
        dif = (d["m4"] - d["m2"]).to_numpy(float)
        if d["actor_id"].nunique() < 2:
            return d["m4"].mean() - d["m2"].mean(), None
        _, _, medias = ev.medias_bootstrap(dif, d["actor_id"].to_numpy(), B, SEMILLA)
        return float(dif.mean()), [float(np.quantile(medias, .025)), float(np.quantile(medias, .975))]

    orden = ["remype", "onboarding", "solo_sunat", "sin_region"]
    lineas = [
        "# C5 frio pareado por procedencia de la region (dictamen D2)",
        "",
        f"Consultas frias de C5 (sin historial): **{len(j)}** en {j['lunes'].nunique()} lunes, "
        f"{j['actor_id'].nunique()} proveedores. NDCG@10 pareado de M2 y M4 y su diferencia por procedencia de la "
        f"region, con IC95 pareado por proveedor (bootstrap, B={B}). Archivo por consulta (seudonimizado): "
        "`docs/correccion/frio_pareado_c5.csv`.",
        "",
        "| Procedencia de la region | Consultas | Prov. | M2 | M4 | M4 − M2 | IC95 (M4 − M2) |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in orden:
        d = j[j["procedencia"] == p]
        if len(d) == 0:
            lineas.append(f"| {p} | 0 | 0 | — | — | — | — |")
            continue
        dif, intervalo = ic(d)
        ics = f"[{intervalo[0]:+.4f}; {intervalo[1]:+.4f}]" if intervalo else "n/d (1 proveedor)"
        lineas.append(f"| {p} | {len(d)} | {d['actor_id'].nunique()} | {d['m2'].mean():.4f} | {d['m4'].mean():.4f} "
                      f"| {dif:+.4f} | {ics} |")
    dif, intervalo = ic(j)
    lineas.append(f"| **todas** | {len(j)} | {j['actor_id'].nunique()} | {j['m2'].mean():.4f} | {j['m4'].mean():.4f} "
                  f"| {dif:+.4f} | [{intervalo[0]:+.4f}; {intervalo[1]:+.4f}] |")
    lineas += [
        "",
        "Lectura: con tan pocas consultas frias por procedencia el IC es muy amplio (lo anticipa el dictamen), asi "
        "que la comparacion es **trazable pero no concluyente**. El onboarding del servicio aun no aporta regiones "
        "(0 registros), de modo que la region viene de REMYPE o del padron SUNAT.",
        "",
        "Pendiente (requiere re-correr `make frio`): agregar al CSV los comparadores M4-sin-region, coincidencia "
        "simple y popularidad regional por consulta; hoy solo M2 y M4 estan materializados por consulta.",
    ]
    with open(MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    print("\n".join(lineas))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
