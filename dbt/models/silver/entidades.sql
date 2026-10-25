-- entidades contratantes (estado actual). los items se unen por entidad_ruc (100 % de coincidencia).

select
    CODCONSUCODE as codigo_consucode,
    case when RUC <> '*' then RUC end as ruc,
    NOMBRE_DE_ENTIDAD as nombre,
    DEPARTAMENTO as departamento,
    PROVINCIA as provincia,
    DISTRITO as distrito,
    CODIGO_SIAF as codigo_siaf,
    ESTADO as estado,
    {{ fecha_dmy2('ULTIMAACTUALIZACION') }} as ultima_actualizacion,
    _snapshot::date as source_snapshot
from {{ ref('stg_entidades') }}
order by codigo_consucode
