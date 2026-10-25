-- remype: la acreditacion es anterior al snapshot en que se observo
-- pac: cada linea empieza en un snapshot real y, si termina, termina despues de empezar
-- sanciones: las que vienen con fin antes del inicio son pocas (hoy 0.3 %); si pasan del 1 % algo cambio
select 'remype' as tabla, remype_key as llave from {{ ref('remype') }}
where valid_from > observed_at
union all
select 'pac_lineas', linea_key from {{ ref('pac_lineas') }}
where valid_from not in (select distinct _snapshot::date from {{ ref('stg_pac') }})
   or (valid_to is not null and valid_to <= valid_from)
union all
select 'sanciones', 'fechas invertidas: ' || count(*) filter (where fechas_invertidas) from {{ ref('sanciones') }}
having avg(fechas_invertidas::int) > 0.01
