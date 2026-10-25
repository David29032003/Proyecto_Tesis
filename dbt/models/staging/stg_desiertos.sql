-- desiertos: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'desiertos') }}
{{ ultimo_snapshot() }}
