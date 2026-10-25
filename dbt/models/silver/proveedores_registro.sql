-- tipo de registro (bienes, servicios, obras, consultor) y ubicacion de los proveedores que ganaron algo en
-- cada anio. es informacion que sale del resultado de los procesos: para un lunes t solo vale la de anios
-- terminados antes de t. las fechas de vigencia solo vienen en los archivos 2018 y 2019.

with base as (
    select
        RUC_PROVEEDOR as codigo,
        REGISTRO as registro,
        try_cast(regexp_extract(_archivo, '(20\d\d)', 1) as integer) as anio_archivo,
        ORIGEN as origen,
        DEPARTAMENTO as departamento,
        PROVINCIA as provincia,
        DISTRITO as distrito,
        {{ fecha('D_FEC_INICIOVIGENCIA') }} as vigencia_inicio,
        {{ fecha('D_FEC_FINVIGENCIA') }} as vigencia_fin,
        _archivo, _snapshot, _fila
    from {{ ref('stg_proveedores') }}
)

select
    b.codigo || '|' || b.registro || '|' || b.anio_archivo as registro_key,
    {{ actor_id('b.codigo') }} as actor_id,
    {{ tipo_codigo('b.codigo') }} as tipo_actor,
    {{ ruc_valido('b.codigo') }} as ruc_valido,
    b.registro,
    b.anio_archivo,
    b.origen,
    b.departamento,
    b.provincia,
    b.distrito,
    b.vigencia_inicio,
    b.vigencia_fin,
    b._archivo as source_archivo,
    b._snapshot::date as source_snapshot,
    m.sha256 as source_sha256
from base b
left join {{ ref('stg_manifest') }} m on m.archivo = b._archivo and m.snapshot = b._snapshot
order by b.anio_archivo, b.codigo, b.registro
