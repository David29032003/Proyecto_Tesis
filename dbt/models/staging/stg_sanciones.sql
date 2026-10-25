-- sanciones: todos los snapshots (su historia solo existe si se guarda cada mes)
select * from {{ source('staging', 'sanciones') }}
