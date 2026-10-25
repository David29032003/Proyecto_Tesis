-- en la fase 0 el 98.6 % de las ofertas encontraba su item. si baja de 98 % algo se rompio en las llaves
-- (por ejemplo, n_item como texto '1.0000000000' contra '1').
select 'ofertas' as tabla, avg((not item_en_items)::int) as sin_item from {{ ref('ofertas') }}
having avg((not item_en_items)::int) > 0.02
union all
select 'adjudicaciones', avg((not item_en_items)::int) from {{ ref('adjudicaciones') }}
having avg((not item_en_items)::int) > 0.02
