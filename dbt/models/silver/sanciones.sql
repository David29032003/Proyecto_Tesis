-- sanciones que impiden contratar (ADR-006): inhabilitacion del tribunal, multa con suspension y
-- mandato judicial. sin nombres: la regla de elegibilidad solo necesita el ruc y las fechas.
-- un proveedor esta impedido el dia t si fecha_inicio <= t y (fecha_fin >= t o no tiene fin).
-- cada archivo trae una ventana movil de 4 anios por fecha_fin (ver sanciones_cobertura): antes de esa
-- ventana faltan las sanciones que ya terminaron, asi que la regla no es verificable.

with base as (
    select
        case _archivo
            when 'sancionados.csv' then 'inhabilitacion_tribunal'
            when 'sancionados_multa.csv' then 'multa'
            when 'inhabilitaciones_judiciales.csv' then 'inhabilitacion_judicial'
        end as tipo,
        -- en los judiciales puede venir un dni o nada; solo se guarda si es un ruc
        case when regexp_full_match(RUC, '(10|15|17|20)\d{9}|[A-Z]\d+') then RUC end as codigo,
        NUMERO_RESOLUCION as numero_resolucion,
        {{ fecha_compacta('FECHA_INICIO') }} as fecha_inicio,
        {{ fecha_compacta('FECHA_FIN') }} as fecha_fin,
        {{ fecha_compacta('FECHA_CORTE') }} as fecha_corte,
        ID_MOTIVO_INFRACCION as motivo_id,
        {{ numero('MONTO') }} as monto_multa,
        _archivo, _snapshot, _fila
    from {{ ref('stg_sanciones') }}
),

-- la misma sancion puede venir repetida en un archivo o en varios snapshots: se queda la del snapshot mas
-- reciente (la fecha de fin puede cambiar) y se anota en que snapshots se vio
unicas as (
    select *,
        min(_snapshot) over w as primer_snapshot,
        max(_snapshot) over w as ultimo_snapshot,
        count(*) over w as copias
    from base
    window w as (partition by tipo, codigo, numero_resolucion, fecha_inicio)
    qualify row_number() over (partition by tipo, codigo, numero_resolucion, fecha_inicio order by _snapshot desc, _fila) = 1
)

select
    u.tipo || '|' || coalesce(u.codigo, '?') || '|' || u.numero_resolucion || '|' || coalesce(u.fecha_inicio::varchar, '?')
        as sancion_key,
    u.tipo,
    u.codigo,
    {{ actor_id('u.codigo') }} as actor_id,
    u.codigo is not null as aplicable,
    u.numero_resolucion,
    u.motivo_id,
    u.monto_multa,
    u.fecha_inicio,
    u.fecha_fin,
    -- 48 sanciones vienen con fin antes del inicio (casi todas un dia antes); no se corrigen: con la regla
    -- inicio <= t <= fin no impiden en ninguna fecha
    coalesce(u.fecha_fin < u.fecha_inicio, false) as fechas_invertidas,
    true as impide_contratar,
    u.fecha_corte,
    u.primer_snapshot::date as observed_first,
    u.ultimo_snapshot::date as observed_last,
    u.copias,
    u._archivo as source_archivo,
    u._snapshot::date as source_snapshot,
    m.sha256 as source_sha256
from unicas u
left join {{ ref('stg_manifest') }} m on m.archivo = u._archivo and m.snapshot = u._snapshot
order by u.tipo, u.codigo, u.fecha_inicio, u.numero_resolucion
