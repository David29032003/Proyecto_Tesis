-- proveedores: de cada archivo anual, el snapshot mas reciente
select * from {{ source('staging', 'proveedores') }}
{{ ultimo_snapshot() }}
