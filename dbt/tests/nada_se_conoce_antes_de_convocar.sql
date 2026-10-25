-- invariantes de tiempo de plata:
--   un item no es visible el mismo dia en que se convoca (se publica en algun momento de ese dia)
--   una oferta o una buena pro no se conocen antes del dia siguiente a la convocatoria
select 'items' as tabla, item_key as llave from {{ ref('items') }}
where visible_desde <= fecha_convocatoria
union all
select 'ofertas', oferta_key from {{ ref('ofertas') }}
where conocida_desde <= fecha_convocatoria::date
union all
select 'adjudicaciones', adjudicacion_key from {{ ref('adjudicaciones') }}
where conocida_desde <= fecha_convocatoria
