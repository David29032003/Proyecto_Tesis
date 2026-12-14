# Proxy "no MYPE por ventas" por monto adjudicado y categoria "region desconocida" (dictamen C3).
#
# La etiqueta mype_estado='no_mype_por_ventas' (pipelines/oro.py) NO lee la condicion MYPE real: es un proxy que
# marca al proveedor cuyo monto adjudicado en 365 dias supera el tope MYPE, y ese proxy SOBRESCRIBE incluso a una
# acreditacion REMYPE vigente. Este script cuantifica dos cosas que pide C3:
#   1. cuantos 'no_mype_por_ventas' tenian ademas una acreditacion REMYPE vigente (la imperfeccion del proxy),
#   2. cuantos perfiles de region 'resto' tienen en realidad departamento desconocido (deberian ser otra categoria).
#
# Salida: docs/correccion/proxy_monto_c3.md
# Uso:  python pipelines/proxy_monto.py   /   make proxy-monto

import os

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(RAIZ, "data", "gold", "perfiles.parquet").replace("\\", "/")
R = os.path.join(RAIZ, "data", "silver", "remype.parquet").replace("\\", "/")
MD = os.path.join(RAIZ, "docs", "correccion", "proxy_monto_c3.md")


def main():
    con = duckdb.connect()
    npv = con.execute(f"select count(*) from read_parquet('{P}') where mype_estado='no_mype_por_ventas'").fetchone()[0]
    npv_actores = con.execute(f"select count(distinct actor_id) from read_parquet('{P}') "
                              f"where mype_estado='no_mype_por_ventas'").fetchone()[0]
    cruce = con.execute(f"""select count(*) from read_parquet('{P}') p
        where p.mype_estado='no_mype_por_ventas'
          and exists (select 1 from read_parquet('{R}') r where r.actor_id=p.actor_id and r.valid_from < p.lunes)
        """).fetchone()[0]
    resto, resto_nulo = con.execute(f"""select
        count(*) filter (where region='resto'),
        count(*) filter (where region='resto' and departamento_principal is null)
        from read_parquet('{P}')""").fetchone()
    con.close()

    md = f"""# Proxy por monto adjudicado y "region desconocida" (dictamen C3)

## 1. "No MYPE por ventas" es un proxy por monto, no la condicion MYPE

En `pipelines/oro.py` la etiqueta se asigna asi (as-of el lunes):

```
mype_estado = 'no_mype_por_ventas'  si adjudicado_365 > tope_MYPE
            = 'acreditada'          si hay condicion REMYPE vigente
            = 'sin_informacion'     en otro caso
```

El primer caso **sobrescribe** al segundo: un proveedor con acreditacion REMYPE vigente pero con monto adjudicado
por encima del tope queda marcado `no_mype_por_ventas`. Por eso la etiqueta debe leerse como
**"excluido por monto adjudicado (proxy)"**, no como "no es MYPE".

Cruce con la acreditacion REMYPE (perfiles actor x lunes):

| | Perfiles | Actores distintos |
|---|---|---|
| `no_mype_por_ventas` (proxy por monto) | {npv:,} | {npv_actores:,} |
| de esos, con acreditacion REMYPE vigente | {cruce:,} | — |

Es decir, en **{cruce:,} de {npv:,}** perfiles ({cruce/npv*100:.0f} %) el proxy excluye por monto a un proveedor que
**si** estaba acreditado como MYPE. El proxy es una cota superior de ventas, util para no tratar como micro a un
proveedor con adjudicaciones grandes, pero no sustituye a la condicion declarada; conviene reportarlo como tal.

## 2. "Region desconocida" debe ser su propia categoria

La region se arma como `lima_callao` / `resto` / `sin_historial`. Un proveedor **con** historial pero con
departamento principal desconocido cae hoy en `resto`, mezclando "otra region del pais" con "region no observada".

| Region | Perfiles |
|---|---|
| `resto` (total) | {resto:,} |
| de esos, con departamento desconocido | {resto_nulo:,} |

Son **{resto_nulo} de {resto:,}**: pocos, pero conviene separarlos como **`region_desconocida`** para no atribuir a
"resto del pais" casos sin region observada. El impacto en los resultados es despreciable por el volumen, pero la
categoria queda limpia.
"""
    with open(MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
