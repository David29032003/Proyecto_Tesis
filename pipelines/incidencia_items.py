# Incidencia del sesgo por revision de items (dictamen A1, paso 2).
#
# Un item de silver se queda con una sola version (prioridad convocatorias > nulos > desiertos, luego la captura
# mas reciente). Si el mismo item aparece en varias fuentes con atributos distintos, la version elegida puede traer
# un cierre, una descripcion, un CUBSO o un monto que no existian en la fecha de decision reconstruida.
#
# Este script mide, sin tocar el pipeline:
#   - a nivel global, cuantos items tienen mas de una version y en cuantos difiere cada atributo;
#   - por corte (V, C1-C4 evaluacion, C5 confirmacion), cuantos CANDIDATOS realmente usados estan afectados.
#
# Importante: cada fuente tiene una sola captura (convocatorias 2026-10-02, nulos/desiertos 2026-10-18), asi que
# "mas de una version" solo surge cuando un item aparece en varias fuentes. El sesgo sistematico de que una unica
# captura tardia refleje el estado final de un atributo que evoluciono no es medible con las capturas disponibles y
# queda declarado como limitacion (ver docs/correccion/disponibilidad_items.md).
#
# Uso:  python pipelines/incidencia_items.py     # escribe docs/correccion/incidencia_items.md

import os

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLATA = os.path.join(RAIZ, "data", "silver", "plata.duckdb")
GOLD = os.path.join(RAIZ, "data", "gold")
SALIDA = os.path.join(RAIZ, "docs", "correccion", "incidencia_items.md")

VERSIONES = """
create or replace temp view versiones as
  select try_cast(CODIGOCONVOCATORIA as bigint) cc, try_cast(N_ITEM as integer) ni,
    FECHAPRESENTACIONPROPUESTA cierre, DESCRIPCION_ITEM descripcion, CODIGOITEM cubso,
    MONTO_REFERENCIAL_ITEM monto, ESTADOITEM estado, CODIGOENTIDAD entidad
  from stg_convocatorias
  union all select try_cast(CODIGOCONVOCATORIA as bigint), try_cast(N_ITEM as integer),
    FECHAPRESENTACIONPROPUESTA, DESCRIPCION_ITEM, CODIGOITEM, MONTO_REFERENCIAL_ITEM_SOLES, ESTADOITEM, CODIGOENTIDAD
  from stg_nulos
  union all select try_cast(CODIGOCONVOCATORIA as bigint), try_cast(N_ITEM as integer),
    FECHAPRESENTACIONPROPUESTA, DESCRIPCION_ITEM, CODIGOITEM, MONTO_REFERENCIAL_ITEM_SOLES, ESTADOITEM, CODIGOENTIDAD
  from stg_desiertos
"""

POR_ITEM = """
create or replace temp view por_item as
  select cc, ni, cc || '-' || ni as item_key, count(*) nver,
    count(distinct cierre) ncierre, count(distinct descripcion) ndesc, count(distinct cubso) ncubso,
    count(distinct monto) nmonto, count(distinct estado) nestado, count(distinct entidad) nentidad
  from versiones group by cc, ni
"""


def global_(con):
    r = con.execute("""select count(*) items, sum((nver>1)::int) multi,
        sum((ncierre>1)::int) cierre, sum((ndesc>1)::int) descripcion, sum((ncubso>1)::int) cubso,
        sum((nmonto>1)::int) monto, sum((nestado>1)::int) estado, sum((nentidad>1)::int) entidad
      from por_item""").df().iloc[0]
    return r


def por_corte(con):
    # candidatos realmente usados por corte (evaluacion y confirmacion) y cuantos estan afectados en algun
    # atributo relevante para la candidatura o las caracteristicas (cierre, descripcion, CUBSO o monto)
    con.execute("""create or replace temp view afectados as
        select item_key from por_item where ncierre>1 or ndesc>1 or ncubso>1 or nmonto>1""")
    return con.execute(f"""
        with cand as (select distinct lunes, item_key from read_parquet('{GOLD}/candidatos.parquet')),
             cons as (select distinct corte, rol, lunes from read_parquet('{GOLD}/consultas.parquet')
                      where rol in ('evaluacion','confirmacion')),
             cc as (select distinct c.corte, k.item_key from cand k join cons c on c.lunes = k.lunes)
        select cc.corte,
            count(distinct cc.item_key) candidatos,
            count(distinct a.item_key) afectados
        from cc left join afectados a using (item_key)
        group by cc.corte order by cc.corte""").df()


def md_global(r):
    filas = [("Ítems candidatos (distintos)", r["items"]), ("Con más de una versión", r["multi"]),
             ("…difieren en fecha de cierre", r["cierre"]), ("…difieren en descripción", r["descripcion"]),
             ("…difieren en CUBSO", r["cubso"]), ("…difieren en monto referencial", r["monto"]),
             ("…difieren en estado", r["estado"]), ("…difieren en entidad", r["entidad"])]
    out = ["| Medida | Ítems |", "|---|---|"]
    out += [f"| {n} | {int(v):,} |" for n, v in filas]
    return "\n".join(out)


def md_corte(df):
    out = ["| Corte | Candidatos evaluados | Afectados | % |", "|---|---|---|---|"]
    for _, f in df.iterrows():
        pct = 100 * f["afectados"] / f["candidatos"] if f["candidatos"] else 0
        out.append(f"| {f['corte']} | {int(f['candidatos']):,} | {int(f['afectados'])} | {pct:.3f} % |")
    return "\n".join(out)


def main():
    con = duckdb.connect(PLATA, read_only=True)
    con.execute(VERSIONES)
    con.execute(POR_ITEM)
    g = global_(con)
    df = por_corte(con)

    texto = (
        "# Incidencia del sesgo por revisión de ítems (dictamen A1)\n\n"
        "Generado por `pipelines/incidencia_items.py` sobre `data/silver/plata.duckdb`.\n\n"
        "Cada fuente tiene una sola captura (convocatorias 2026-10-02; nulos y desiertos 2026-10-18), de modo que "
        "la discrepancia entre versiones solo aparece cuando un mismo ítem está en más de una fuente. La versión que "
        "`silver` conserva (prioridad convocatorias > nulos > desiertos, luego la captura más reciente) puede traer "
        "un atributo distinto del de la fuente alternativa.\n\n"
        "## Global (todos los ítems candidatos)\n\n" + md_global(g) + "\n\n"
        "## Candidatos realmente evaluados, por corte\n\n"
        "Afectado = el ítem aparece en más de una versión y difieren su cierre, su descripción, su CUBSO o su monto "
        "(los atributos que entran en la candidatura o en las características).\n\n" + md_corte(df) + "\n\n"
        "## Lectura\n\n"
        f"De los {int(g['items']):,} ítems candidatos, solo {int(g['multi'])} tienen más de una versión "
        f"(≈ {100*g['multi']/g['items']:.3f} %). Entre los candidatos realmente usados en la evaluación, los "
        "afectados son una fracción de milésimas por corte. El sesgo por revisión de ítems, en la parte que las "
        "capturas permiten medir, no mueve de forma apreciable la población evaluada.\n\n"
        "Lo que estas capturas **no** permiten medir es el caso en que una única captura tardía refleje el estado "
        "final de un atributo que evolucionó después de la fecha de decisión (una descripción editada o un cierre "
        "prorrogado dentro de la misma fuente). Eso se declara como limitación en "
        "`docs/correccion/disponibilidad_items.md` y obliga a reformular las afirmaciones absolutas del manuscrito.\n"
    )
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
