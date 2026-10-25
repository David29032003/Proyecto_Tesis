-- convocatorias: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'convocatorias') }}
{{ ultimo_snapshot() }}
