-- consorcios: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'consorcios') }}
{{ ultimo_snapshot() }}
