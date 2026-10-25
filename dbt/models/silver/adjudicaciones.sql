-- adjudicaciones: un ganador por item (algunos items tienen varios). es el nivel fuerte de la etiqueta
-- ("gano") y tampoco decide si un item es candidato.
-- conocida_desde: dia siguiente a la buena pro (o al consentimiento si falta la buena pro). si no hay
-- ninguna de las dos, el dia siguiente a la convocatoria.

with base as (
    select
        {{ entero('CODIGOCONVOCATORIA') }} as codigo_convocatoria,
        {{ entero('N_ITEM') }} as n_item,
        RUC_PROVEEDOR as ganador_codigo,
        TIPO_PROVEEDOR as tipo_proveedor,
        ESTADO_ITEM as estado_item,
        {{ numero('CANTIDAD_ADJUDICADO_ITEM') }} as cantidad_adjudicada,
        {{ numero('MONTO_REFERENCIAL_ITEM_SOLES') }} as monto_referencial_soles,
        {{ numero('MONTO_ADJUDICADO_ITEM_SOLES') }} as monto_adjudicado_soles,
        {{ fecha('FECHA_CONVOCATORIA') }} as fecha_convocatoria,
        {{ fecha('FECHA_BUENAPRO') }} as fecha_buena_pro,
        {{ fecha('FECHA_CONSENTIMIENTO_BP') }} as fecha_consentimiento,
        _archivo, _snapshot, _fila
    from {{ ref('stg_adjudicaciones') }}
),

unicas as (
    select *, count(*) over (partition by codigo_convocatoria, n_item, ganador_codigo) as copias
    from base
    qualify row_number() over (partition by codigo_convocatoria, n_item, ganador_codigo order by _snapshot desc, _fila) = 1
)

select
    u.codigo_convocatoria || '-' || u.n_item || '|' || coalesce(u.ganador_codigo, '?') as adjudicacion_key,
    u.codigo_convocatoria || '-' || u.n_item as item_key,
    u.codigo_convocatoria,
    u.n_item,
    {{ actor_id('u.ganador_codigo') }} as ganador_actor_id,
    coalesce({{ tipo_codigo('u.ganador_codigo') }}, 'sin_codigo') as tipo_ganador,
    {{ ruc_valido('u.ganador_codigo') }} as ruc_valido,
    u.tipo_proveedor,
    u.estado_item,
    u.cantidad_adjudicada,
    u.monto_referencial_soles,
    u.monto_adjudicado_soles,
    u.fecha_convocatoria,
    u.fecha_buena_pro,
    u.fecha_consentimiento,
    -- piso: el dia siguiente a la convocatoria (11 buenas pro vienen con fecha anterior a la convocatoria)
    greatest(coalesce(u.fecha_buena_pro, u.fecha_consentimiento), u.fecha_convocatoria) + 1 as conocida_desde,
    i.item_key is not null as item_en_items,
    u.copias,
    u._archivo as source_archivo,
    u._snapshot::date as source_snapshot,
    u._fila as source_fila,
    m.sha256 as source_sha256
from unicas u
left join {{ ref('items') }} i on i.codigo_convocatoria = u.codigo_convocatoria and i.n_item = u.n_item
left join {{ ref('stg_manifest') }} m on m.archivo = u._archivo and m.snapshot = u._snapshot
order by u.codigo_convocatoria, u.n_item, u.ganador_codigo
