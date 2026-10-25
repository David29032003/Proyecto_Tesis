-- entidades: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'entidades') }}
{{ ultimo_snapshot() }}
