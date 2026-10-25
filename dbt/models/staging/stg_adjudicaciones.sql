-- adjudicaciones: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'adjudicaciones') }}
{{ ultimo_snapshot() }}
