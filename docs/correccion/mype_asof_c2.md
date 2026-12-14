# Condición MYPE *as-of*: columna verificable y reconstrucción de la vigencia (dictamen C2)

## Columna exportada

La condición MYPE *as-of* de cada consulta ya está publicada, una fila por consulta, en
`docs/correccion/metricas_por_consulta_segmentos.csv` (columna `mype_estado`, sin identificadores directos). Los
conteos en la muestra de evaluación C1–C4 coinciden con los del dictamen:

| `mype_estado` (as-of el lunes) | Consultas |
|---|---|
| acreditada | 7 792 |
| sin_informacion | 16 728 |
| no_mype_por_ventas (proxy por monto, ver C3) | 1 480 |

## Cómo se reconstruye la vigencia

La fuente REMYPE trae, por acreditación, dos fechas distintas (`dbt/models/silver/remype.sql`):

- **`valid_from` = `fecha_acreditacion`**: cuándo la acreditación tuvo efecto en el mundo real.
- **`observed_at` = primer snapshot**: cuándo *nosotros* capturamos ese registro (la primera vez que aparece en un
  archivo del portal).

La condición *as-of* el lunes `t` se arma con la macro `mype_asof(t)` (`pipelines/asof.sql`):

```sql
select ruc, actor_id, arg_max(condicion, valid_from) as condicion, max(valid_from) as acreditada_desde
from remype
where valid_from < t::date      -- la acreditacion ya tenia efecto antes de t
group by ruc, actor_id;
```

Es decir, se usa **`valid_from`** (la fecha de efecto real), no `observed_at`: la condición refleja lo que era
cierto en el mundo antes de `t`, con la acreditación más reciente previa a `t` (`arg_max` por `valid_from`). Que el
registro se capturara después no la adelanta ni la atrasa.

## Retiros de acreditación (limitación declarada)

La fuente REMYPE es un único PDF exportado en 2018, sin vigencias de baja: `valid_to` es siempre nulo. Por eso una
acreditación se trata como vigente desde `valid_from` en adelante y **no se observan los retiros** posteriores de la
condición MYPE. La dirección del sesgo es conocida y acotada:

- Solo puede **sobreestimar** la acreditación de un proveedor que la perdió después de 2018, nunca inventar una que
  no existió.
- El caso más preocupante —un proveedor que dejó de ser MYPE por crecer— queda cubierto por el proxy de monto
  (`no_mype_por_ventas`, dictamen C3), que lo excluye por el monto adjudicado aunque figure acreditado.
- La etiqueta es *secundaria* (H2 es exploratoria): no entra al objetivo principal ni a la adopción de M2.

Reconstruir las bajas exigiría una fuente REMYPE con vigencias (altas y bajas fechadas), que el portal no publica.
Queda como limitación explícita en §3.6.
