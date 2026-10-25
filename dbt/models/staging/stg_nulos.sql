-- nulos: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'nulos') }}
{{ ultimo_snapshot() }}
