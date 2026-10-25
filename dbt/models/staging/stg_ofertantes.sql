-- ofertantes: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'ofertantes') }}
{{ ultimo_snapshot() }}
