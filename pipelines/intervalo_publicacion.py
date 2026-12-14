# Intervalo entre el cierre del item y la buena pro (dictamen A2).
#
# Cuantifica cuanto se retrasaria la disponibilidad de las senales de terceros si se exigiera la fecha de la buena
# pro en vez de la apertura (cierre). Una fila por item adjudicado.
#
# Uso:  python pipelines/intervalo_publicacion.py

import os
import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLATA = os.path.join(RAIZ, "data", "silver", "plata.duckdb")

CONSULTA = """
with it as (select item_key, max(cierre_item) cierre from ofertas group by 1),
     ad as (select item_key, min(fecha_buena_pro) bpro from adjudicaciones group by 1)
select count(*) n,
   median(datediff('day', it.cierre, ad.bpro)) mediana,
   quantile_cont(datediff('day', it.cierre, ad.bpro), 0.25) q25,
   quantile_cont(datediff('day', it.cierre, ad.bpro), 0.75) q75,
   quantile_cont(datediff('day', it.cierre, ad.bpro), 0.90) q90,
   avg((datediff('day', it.cierre, ad.bpro) > 0)::int) frac_posterior
from it join ad using (item_key)
where ad.bpro is not null and it.cierre is not null
"""


def main():
    con = duckdb.connect(PLATA, read_only=True)
    n, med, q25, q75, q90, frac = con.execute(CONSULTA).fetchone()
    con.close()
    print(f"items adjudicados con fechas : {n:,}")
    print(f"intervalo cierre -> buena pro (dias)")
    print(f"  mediana : {med:g}")
    print(f"  Q25/Q75/Q90 : {q25:g} / {q75:g} / {q90:g}")
    print(f"  fraccion con buena pro posterior al cierre : {frac:.3f}")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
