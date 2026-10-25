-- actores: todos los codigos que aparecen como postor, ganador, proveedor o consorcio (ADR-002, ADR-005).
-- solo identidad: no lleva agregados como "primera oferta", porque dependen de todo el periodo y meterian
-- informacion futura en un perfil as-of. los usuarios del recomendador son los de tipo_actor = 'proveedor'.

with codigos as (
    select RUC_CODIGO_POSTOR as codigo, 'ofertantes' as fuente from {{ ref('stg_ofertantes') }}
    union all select RUC_PROVEEDOR, 'adjudicaciones' from {{ ref('stg_adjudicaciones') }}
    union all select RUC_PROVEEDOR, 'proveedores' from {{ ref('stg_proveedores') }}
    union all select RUC_CONSORCIO, 'consorcios' from {{ ref('stg_consorcios') }}
    union all select RUC_MIEMBRO, 'consorcios' from {{ ref('stg_consorcios') }}
),

distintos as (
    select codigo, string_agg(distinct fuente, ',' order by fuente) as fuentes
    from codigos
    where codigo is not null
    group by codigo
)

select
    {{ actor_id('codigo') }} as actor_id,
    codigo,
    {{ tipo_codigo('codigo') }} as tipo_actor,
    case when {{ tipo_codigo('codigo') }} = 'proveedor' then codigo end as ruc,
    case when {{ tipo_codigo('codigo') }} = 'proveedor' then left(codigo, 2) end as tipo_ruc,
    case when {{ tipo_codigo('codigo') }} = 'proveedor' then
        case when left(codigo, 2) = '20' then 'juridica' else 'natural' end end as persona,
    {{ ruc_valido('codigo') }} as ruc_valido,
    fuentes
from distintos
order by codigo
