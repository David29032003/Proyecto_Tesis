-- ofertas: un postor presento oferta a un item (listado de ofertantes). es la etiqueta principal
-- (label_source, ADR-004) y nunca decide si un item es candidato.
--
-- conocida_desde: dia en que la oferta ya es informacion publica. se toma el dia siguiente a la fecha mas
-- tardia entre la presentacion de la oferta y el cierre del item, porque las ofertas se conocen despues del
-- acto de presentacion. un perfil del proveedor en el lunes t solo puede usar ofertas con conocida_desde <= t.

with base as (
    select
        {{ entero('CODIGO_CONVOCATORIA') }} as codigo_convocatoria,
        {{ entero('N_ITEM') }} as n_item,
        RUC_CODIGO_POSTOR as postor_codigo,
        {{ fecha_hora('FECHACONVOCATORIA') }} as fecha_convocatoria,
        {{ fecha('FECHA_PRESENTACION_PROPUESTA') }} as fecha_presentacion_oferta,
        _archivo, _snapshot, _fila
    from {{ ref('stg_ofertantes') }}
),

unicas as (
    select *, count(*) over (partition by codigo_convocatoria, n_item, postor_codigo) as copias
    from base
    qualify row_number() over (partition by codigo_convocatoria, n_item, postor_codigo order by _snapshot desc, _fila) = 1
)

select
    u.codigo_convocatoria || '-' || u.n_item || '|' || u.postor_codigo as oferta_key,
    u.codigo_convocatoria || '-' || u.n_item as item_key,
    u.codigo_convocatoria,
    u.n_item,
    {{ actor_id('u.postor_codigo') }} as postor_actor_id,
    {{ tipo_codigo('u.postor_codigo') }} as tipo_postor,
    {{ ruc_valido('u.postor_codigo') }} as ruc_valido,
    u.fecha_convocatoria,
    u.fecha_presentacion_oferta,
    i.abierto_hasta as cierre_item,
    -- piso: el dia siguiente a la convocatoria (hay ~10 mil ofertas con fechas de presentacion anteriores a
    -- la convocatoria, un error de la fuente)
    -- (greatest ignora los nulos)
    greatest(u.fecha_presentacion_oferta, i.abierto_hasta, u.fecha_convocatoria::date) + 1 as conocida_desde,
    i.item_key is not null as item_en_items,
    u.copias,
    u._archivo as source_archivo,
    u._snapshot::date as source_snapshot,
    u._fila as source_fila,
    m.sha256 as source_sha256
from unicas u
left join {{ ref('items') }} i on i.codigo_convocatoria = u.codigo_convocatoria and i.n_item = u.n_item
left join {{ ref('stg_manifest') }} m on m.archivo = u._archivo and m.snapshot = u._snapshot
order by u.codigo_convocatoria, u.n_item, u.postor_codigo
