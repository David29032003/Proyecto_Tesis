-- identidad de los actores (ADR-002 y ADR-005)

-- que es un codigo de postor o ganador:
--   proveedor       RUC de 11 digitos (10, 15 y 17 personas naturales; 20 personas juridicas)
--   consorcio       codigo del SEACE de hasta 7 digitos
--   no_domiciliado  codigo con letra (L..., I...) u 11 digitos que no empiezan como un RUC (99...)
--   invalido        cualquier otra cosa (por ejemplo un nombre en vez del ruc)
{% macro tipo_codigo(c) -%}
case
    when regexp_full_match({{ c }}, '(10|15|17|20)\d{9}') then 'proveedor'
    when regexp_full_match({{ c }}, '\d{1,7}') then 'consorcio'
    when regexp_full_match({{ c }}, '[A-Z]\d+|\d{11}') then 'no_domiciliado'
    else 'invalido'
end
{%- endmacro %}

-- id interno estable y distinto del ruc. es un seudonimo (sha-256 del codigo), no una anonimizacion:
-- quien tenga la lista de rucs puede recalcularlo.
{% macro actor_id(c) -%}
case when {{ c }} is not null then 'a' || left(sha256('actor:' || {{ c }}), 16) end
{%- endmacro %}

-- digito verificador del RUC (modulo 11 con pesos 5 4 3 2 7 6 5 4 3 2)
{% macro ruc_valido(c) -%}
coalesce(regexp_full_match({{ c }}, '(10|15|17|20)\d{9}') and
    (11 - (  try_cast(substr({{ c }}, 1, 1) as int) * 5 + try_cast(substr({{ c }}, 2, 1) as int) * 4
           + try_cast(substr({{ c }}, 3, 1) as int) * 3 + try_cast(substr({{ c }}, 4, 1) as int) * 2
           + try_cast(substr({{ c }}, 5, 1) as int) * 7 + try_cast(substr({{ c }}, 6, 1) as int) * 6
           + try_cast(substr({{ c }}, 7, 1) as int) * 5 + try_cast(substr({{ c }}, 8, 1) as int) * 4
           + try_cast(substr({{ c }}, 9, 1) as int) * 3 + try_cast(substr({{ c }}, 10, 1) as int) * 2) % 11) % 10
    = try_cast(substr({{ c }}, 11, 1) as int), false)
{%- endmacro %}

-- de cada archivo anual se usa el snapshot mas reciente: el portal corrige hacia atras y el ultimo es el mas completo
{% macro ultimo_snapshot() -%}
qualify _snapshot = max(_snapshot) over (partition by _archivo)
{%- endmacro %}
