-- conversiones de texto (staging) a tipos de plata

-- '1', '1.0000000000' o '575932' -> entero
{% macro entero(c) -%}
try_cast(try_cast({{ c }} as double) as bigint)
{%- endmacro %}

-- montos: '80860.3000000000', '0E-10'
{% macro numero(c) -%}
try_cast({{ c }} as double)
{%- endmacro %}

-- fechas de CONOSCE: aaaa-mm-dd (celdas de fecha de excel) o dd/mm/aaaa (celdas de texto)
{% macro fecha(c) -%}
try_strptime(left({{ c }}, 10), ['%Y-%m-%d', '%d/%m/%Y'])::date
{%- endmacro %}

-- fecha y hora cuando la trae (ofertantes: '2026-01-12 13:59:00')
{% macro fecha_hora(c) -%}
try_strptime({{ c }}, ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y'])
{%- endmacro %}

-- sanciones: aaaammdd
{% macro fecha_compacta(c) -%}
try_strptime({{ c }}, '%Y%m%d')::date
{%- endmacro %}

-- entidades: dd/mm/aa
{% macro fecha_dmy2(c) -%}
try_strptime({{ c }}, '%d/%m/%y')::date
{%- endmacro %}

-- texto de plata: mayusculas, espacios simples y, si venia con '¿', la version reparada (pipelines/reparar_texto.py)
{% macro texto(c, reparado) -%}
trim(regexp_replace(upper(coalesce({{ reparado }}, {{ c }})), '\s+', ' ', 'g'))
{%- endmacro %}
