-- desde cuando cada listado de sanciones esta completo. cada archivo trae las sanciones vigentes y las que
-- terminaron en los 4 anios anteriores a su fecha de corte (verificado en la fase 0). con varios snapshots,
-- la cobertura empieza en la del snapshot mas antiguo.

select
    tipo,
    (min(fecha_corte) - interval 4 year)::date as cobertura_desde,
    max(fecha_corte) as ultimo_corte,
    count(distinct source_snapshot) as snapshots
from (
    select
        case _archivo
            when 'sancionados.csv' then 'inhabilitacion_tribunal'
            when 'sancionados_multa.csv' then 'multa'
            when 'inhabilitaciones_judiciales.csv' then 'inhabilitacion_judicial'
        end as tipo,
        {{ fecha_compacta('FECHA_CORTE') }} as fecha_corte,
        _snapshot as source_snapshot
    from {{ ref('stg_sanciones') }}
)
group by tipo
order by tipo
