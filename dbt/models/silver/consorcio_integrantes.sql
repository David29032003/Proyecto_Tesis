-- tabla puente consorcio <-> integrante (ADR-005). solo trae los consorcios que ganaron algun item.
-- anio es el del archivo (el anio de la convocatoria que ganaron); cada consorcio aparece en un solo anio.

with base as (
    select
        RUC_CONSORCIO as consorcio_codigo,
        RUC_MIEMBRO as integrante_codigo,
        {{ entero('"AÑO"') }}::integer as anio,
        _archivo, _snapshot, _fila
    from {{ ref('stg_consorcios') }}
    qualify row_number() over (partition by RUC_CONSORCIO, RUC_MIEMBRO, "AÑO" order by _snapshot desc, _fila) = 1
)

select
    b.consorcio_codigo || '|' || b.integrante_codigo || '|' || b.anio as integrante_key,
    {{ actor_id('b.consorcio_codigo') }} as consorcio_actor_id,
    b.consorcio_codigo,
    {{ actor_id('b.integrante_codigo') }} as integrante_actor_id,
    {{ tipo_codigo('b.integrante_codigo') }} as tipo_integrante,
    {{ ruc_valido('b.integrante_codigo') }} as ruc_valido,
    b.anio,
    b._archivo as source_archivo,
    b._snapshot::date as source_snapshot,
    m.sha256 as source_sha256
from base b
left join {{ ref('stg_manifest') }} m on m.archivo = b._archivo and m.snapshot = b._snapshot
order by b.anio, b.consorcio_codigo, b.integrante_codigo
