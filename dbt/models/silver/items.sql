-- items: una fila por item convocado (codigo de convocatoria + n.o de item), venga de convocatorias
-- adjudicadas, desiertos o nulos (ADR-004). es la fuente de candidatos: su fecha de convocatoria y de
-- presentacion no dependen de como termino el proceso.
--
-- ventana (lectura a nivel de dia del ADR-004, las fechas no traen hora):
--   visible_desde = dia siguiente a la convocatoria (se publico en algun momento de ese dia)
--   abierto_hasta = dia de presentacion de ofertas (ese dia todavia se puede presentar)
--   el item es candidato el lunes t si visible_desde <= t <= abierto_hasta (ver pipelines/asof.sql)

with fuentes as (
    select 'convocatorias' as candidate_source, 1 as prioridad,
        CODIGOCONVOCATORIA, N_ITEM, PROCESO, CODIGOENTIDAD, ENTIDAD_RUC, TIPOENTIDAD, SECTOR,
        OBJETOCONTRACTUAL, TIPOPROCESOSELECCION, SISTEMA_CONTRATACION, TIPOCOMPRA as TIPO_COMPRA,
        DESCRIPCION_PROCESO, DESCRIPCION_ITEM, CODIGOITEM, ITEMCUBSO, UNIDAD_MEDIDA, PAQUETE, ESTADOITEM,
        MONTO_REFERENCIAL_ITEM as MONTO, MONEDA, DEPARTAMENTO_ITEM, PROVINCIA_ITEM, DISTRITO_ITEM,
        FECHA_CONVOCATORIA, FECHAINTEGRACIONBASES, FECHAPRESENTACIONPROPUESTA, _archivo, _snapshot, _fila
    from {{ ref('stg_convocatorias') }}
    union all
    select 'nulos', 2,
        CODIGOCONVOCATORIA, N_ITEM, PROCESO, CODIGOENTIDAD, ENTIDAD_RUC, TIPOENTIDAD, null,
        OBJETOCONTRACTUAL, TIPOPROCESOSELECCION, SISTEMA_CONTRATACION, TIPO_COMPRA,
        DESCRIPCION_PROCESO, DESCRIPCION_ITEM, CODIGOITEM, ITEMCUBSO, UNIDAD_MEDIDA, PAQUETE, ESTADOITEM,
        MONTO_REFERENCIAL_ITEM_SOLES, 'Soles', DEPARTAMENTO_ITEM, PROVINCIA_ITEM, DISTRITO_ITEM,
        FECHA_CONVOCATORIA, FECHAINTEGRACIONBASES, FECHAPRESENTACIONPROPUESTA, _archivo, _snapshot, _fila
    from {{ ref('stg_nulos') }}
    union all
    select 'desiertos', 3,
        CODIGOCONVOCATORIA, N_ITEM, PROCESO, CODIGOENTIDAD, ENTIDAD_RUC, TIPOENTIDAD, null,
        OBJETOCONTRACTUAL, TIPOPROCESOSELECCION, SISTEMA_CONTRATACION, TIPO_COMPRA,
        DESCRIPCION_PROCESO, DESCRIPCION_ITEM, CODIGOITEM, ITEMCUBSO, UNIDAD_MEDIDA, PAQUETE, ESTADOITEM,
        MONTO_REFERENCIAL_ITEM_SOLES, 'Soles', DEPARTAMENTO_ITEM, PROVINCIA_ITEM, DISTRITO_ITEM,
        FECHA_CONVOCATORIA, FECHAINTEGRACIONBASES, FECHAPRESENTACIONPROPUESTA, _archivo, _snapshot, _fila
    from {{ ref('stg_desiertos') }}
),

con_llave as (
    -- duckdb no distingue mayusculas en los nombres: N_ITEM (texto) y n_item (entero) chocarian
    select * exclude (CODIGOCONVOCATORIA, N_ITEM),
        {{ entero('CODIGOCONVOCATORIA') }} as codigo_convocatoria,
        {{ entero('N_ITEM') }} as n_item
    from fuentes
),

-- un mismo item puede venir en dos fuentes (170 casos) o repetido en una (11 casos)
en_fuentes as (
    select codigo_convocatoria, n_item,
        string_agg(distinct candidate_source, ',' order by candidate_source) as fuentes,
        count(*) as filas_origen
    from con_llave
    group by all
),

elegido as (
    select * from con_llave
    -- se queda la fila de la convocatoria adjudicada si existe; si no, la de nulos y luego desiertos
    qualify row_number() over (partition by codigo_convocatoria, n_item
                               order by prioridad, _snapshot desc, ESTADOITEM, _fila) = 1
)

select
    e.codigo_convocatoria || '-' || e.n_item as item_key,
    e.codigo_convocatoria,
    e.n_item,
    e.PROCESO as proceso,
    try_cast(regexp_extract(e.PROCESO, '-(\d+)$', 1) as integer) as n_convocatoria,
    e.CODIGOENTIDAD as codigo_entidad,
    e.ENTIDAD_RUC as entidad_ruc,
    e.TIPOENTIDAD as tipo_entidad,
    e.SECTOR as sector,
    e.OBJETOCONTRACTUAL as objeto,
    e.TIPOPROCESOSELECCION as tipo_proceso,
    fp.familia as familia_proceso,
    fp.competitivo,
    e.SISTEMA_CONTRATACION as sistema_contratacion,
    e.TIPO_COMPRA as tipo_compra,
    {{ texto('e.DESCRIPCION_PROCESO', 'tp.texto_reparado') }} as descripcion_proceso,
    {{ texto('e.DESCRIPCION_ITEM', 'ti.texto_reparado') }} as descripcion_item,
    e.DESCRIPCION_ITEM as descripcion_item_original,
    coalesce(contains(e.DESCRIPCION_ITEM, '¿'), false) as texto_danado,
    e.CODIGOITEM as cubso,
    e.ITEMCUBSO as cubso_descripcion,
    e.UNIDAD_MEDIDA as unidad_medida,
    e.PAQUETE = 'SI' as paquete,
    {{ numero('e.MONTO') }} as monto_referencial,
    case when e.MONEDA = 'Nuevos Soles' then 'Soles' else e.MONEDA end as moneda,
    case when e.MONEDA in ('Soles', 'Nuevos Soles') then {{ numero('e.MONTO') }} end as monto_referencial_soles,
    e.DEPARTAMENTO_ITEM as departamento,
    e.PROVINCIA_ITEM as provincia,
    e.DISTRITO_ITEM as distrito,
    {{ fecha('e.FECHA_CONVOCATORIA') }} as fecha_convocatoria,
    {{ fecha('e.FECHAINTEGRACIONBASES') }} as fecha_integracion_bases,
    {{ fecha('e.FECHAPRESENTACIONPROPUESTA') }} as fecha_presentacion,
    {{ fecha('e.FECHA_CONVOCATORIA') }} + 1 as visible_desde,
    {{ fecha('e.FECHAPRESENTACIONPROPUESTA') }} as abierto_hasta,
    e.ESTADOITEM as estado_item,
    e.candidate_source,
    f.fuentes,
    f.filas_origen,
    try_cast(regexp_extract(e._archivo, '(20\d\d)', 1) as integer) as anio_archivo,
    e._archivo as source_archivo,
    e._snapshot::date as source_snapshot,
    e._fila as source_fila,
    m.sha256 as source_sha256
from elegido e
join en_fuentes f using (codigo_convocatoria, n_item)
left join {{ ref('familias_proceso') }} fp on fp.tipo_proceso = e.TIPOPROCESOSELECCION
left join {{ ref('stg_textos') }} ti on ti.texto_original = e.DESCRIPCION_ITEM
left join {{ ref('stg_textos') }} tp on tp.texto_original = e.DESCRIPCION_PROCESO
left join {{ ref('stg_manifest') }} m on m.archivo = e._archivo and m.snapshot = e._snapshot
order by e.codigo_convocatoria, e.n_item
