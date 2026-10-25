-- PAC versionado por snapshot (H-11). el portal solo publica la ultima version del plan, asi que la unica
-- historia confiable es la que se arma guardando un snapshot cada mes.
--
-- grano: una linea del plan (pac_key + contenido) por periodo en que estuvo publicada.
--   pac_key    = entidad + anio + n.o de referencia + n.o de item
--   linea_hash = md5 del contenido (un mismo item puede tener varias lineas, una por lugar de entrega)
--   valid_from = primer snapshot en que se vio esa linea
--   valid_to   = primer snapshot posterior en que ya no estaba (vacio si sigue en el ultimo)
-- version_declarada y fecha_version_declarada son las que trae el archivo: no sirven como "visible desde"
-- porque son de la ultima modificacion (en el 6.9 % de los casos la convocatoria fue antes).
-- antes del primer snapshot (2026-10-02) el PAC no es evaluable.

with base as (
    -- los numeros se comparan ya convertidos, para que '16' y '16.0' no parezcan versiones distintas
    select
        CODIGOENTIDAD || '|' || {{ entero('"AÑO"') }} || '|' || {{ entero('N_REFERENCIA') }} || '|'
            || {{ entero('N_ITEM') }} as pac_key,
        md5(concat_ws('|', {{ entero('VERSION') }}, {{ fecha('FECHA_PUBLICACION') }}, DESCRIPCION_PROCESO,
                      TIPOPROCESOSELECCION, OBJETOCONTRACTUAL, DESCRIPCION_ITEM, {{ numero('CANTIDAD') }},
                      UNIDAD_MEDIDA, CODIGOUBIGEO_ITEM, {{ entero('MES_PREVISTO') }}, CODIGOUBIGEO_ENT)) as linea_hash,
        *
    from {{ ref('stg_pac') }}
),

-- copias exactas dentro de un mismo snapshot se juntan en una sola linea
por_snapshot as (
    select pac_key, linea_hash, _snapshot, count(*) as copias,
        arg_min(_archivo, _fila) as _archivo, min(_fila) as _fila
    from base
    group by pac_key, linea_hash, _snapshot
),

snapshots as (
    select _snapshot, dense_rank() over (order by _snapshot) as k, lead(_snapshot) over (order by _snapshot) as siguiente
    from (select distinct _snapshot from base)
),

-- tramos de snapshots seguidos en que la linea estuvo presente
tramos as (
    select p.*, s.k - row_number() over (partition by p.pac_key, p.linea_hash order by s.k) as tramo
    from por_snapshot p join snapshots s using (_snapshot)
),

periodos as (
    select pac_key, linea_hash, tramo,
        min(_snapshot) as desde, max(_snapshot) as hasta, count(*) as snapshots_vistos,
        max(copias) as copias, arg_min(_archivo, _snapshot) as _archivo, arg_min(_fila, _snapshot) as _fila
    from tramos
    group by all
)

select
    p.pac_key || '|' || p.linea_hash || '|' || p.desde as linea_key,
    p.pac_key,
    p.linea_hash,
    {{ entero('b."AÑO"') }}::integer as anio,
    b.CODIGOENTIDAD as codigo_entidad,
    b.RUC_ENTIDAD as ruc_entidad,
    {{ entero('b.N_REFERENCIA') }} as n_referencia,
    {{ entero('b.N_ITEM') }} as n_item,
    {{ entero('b.VERSION') }}::integer as version_declarada,
    {{ fecha('b.FECHA_PUBLICACION') }} as fecha_version_declarada,
    b.OBJETOCONTRACTUAL as objeto,
    b.TIPOPROCESOSELECCION as tipo_proceso,
    {{ texto('b.DESCRIPCION_PROCESO', 'tp.texto_reparado') }} as descripcion_proceso,
    {{ texto('b.DESCRIPCION_ITEM', 'ti.texto_reparado') }} as descripcion_item,
    {{ numero('b.CANTIDAD') }} as cantidad,
    b.UNIDAD_MEDIDA as unidad_medida,
    b.DEPARTAMENTO as departamento,
    b.PROVINCIA as provincia,
    b.DISTRITO as distrito,
    b.CODIGOUBIGEO_ITEM as ubigeo_item,
    {{ entero('b.MES_PREVISTO') }}::integer as mes_previsto,
    coalesce({{ entero('b.MES_PREVISTO') }} between 1 and 12, false) as mes_previsto_valido,
    p.desde::date as valid_from,
    s.siguiente::date as valid_to,
    p.snapshots_vistos,
    p.copias,
    p._archivo as source_archivo,
    p.desde::date as source_snapshot,
    m.sha256 as source_sha256
from periodos p
join base b on b.pac_key = p.pac_key and b.linea_hash = p.linea_hash and b._snapshot = p.desde
    and b._archivo = p._archivo and b._fila = p._fila
join snapshots s on s._snapshot = p.hasta
left join {{ ref('stg_textos') }} ti on ti.texto_original = b.DESCRIPCION_ITEM
left join {{ ref('stg_textos') }} tp on tp.texto_original = b.DESCRIPCION_PROCESO
left join {{ ref('stg_manifest') }} m on m.archivo = p._archivo and m.snapshot = p.desde
order by p.pac_key, p.linea_hash, p.desde
