-- ninguna fecha que venia escrita puede quedar vacia al convertirla (por ejemplo un 31/02).
-- la ingesta ya reviso el formato; aca se revisa que sea una fecha que existe.
{% set columnas = [
    ('stg_convocatorias', 'FECHA_CONVOCATORIA', 'fecha'), ('stg_convocatorias', 'FECHAINTEGRACIONBASES', 'fecha'),
    ('stg_convocatorias', 'FECHAPRESENTACIONPROPUESTA', 'fecha'),
    ('stg_desiertos', 'FECHA_CONVOCATORIA', 'fecha'), ('stg_desiertos', 'FECHAPRESENTACIONPROPUESTA', 'fecha'),
    ('stg_nulos', 'FECHA_CONVOCATORIA', 'fecha'), ('stg_nulos', 'FECHAPRESENTACIONPROPUESTA', 'fecha'),
    ('stg_ofertantes', 'FECHACONVOCATORIA', 'fecha_hora'), ('stg_ofertantes', 'FECHA_PRESENTACION_PROPUESTA', 'fecha'),
    ('stg_adjudicaciones', 'FECHA_CONVOCATORIA', 'fecha'), ('stg_adjudicaciones', 'FECHA_BUENAPRO', 'fecha'),
    ('stg_adjudicaciones', 'FECHA_CONSENTIMIENTO_BP', 'fecha'),
    ('stg_proveedores', 'D_FEC_INICIOVIGENCIA', 'fecha'), ('stg_proveedores', 'D_FEC_FINVIGENCIA', 'fecha'),
    ('stg_pac', 'FECHA_PUBLICACION', 'fecha'),
    ('stg_sanciones', 'FECHA_CORTE', 'compacta'), ('stg_sanciones', 'FECHA_INICIO', 'compacta'),
    ('stg_sanciones', 'FECHA_FIN', 'compacta'),
    ('stg_entidades', 'ULTIMAACTUALIZACION', 'dmy2'),
    ('stg_remype', 'FECHA_SOLICITUD', 'fecha'), ('stg_remype', 'FECHA_ACREDITACION', 'fecha'),
] %}
{% for modelo, columna, formato in columnas %}
select '{{ modelo }}.{{ columna }}' as columna, count(*) as filas
from {{ ref(modelo) }}
where {{ columna }} is not null and
    {% if formato == 'fecha' %}{{ fecha(columna) }}
    {% elif formato == 'fecha_hora' %}{{ fecha_hora(columna) }}
    {% elif formato == 'compacta' %}{{ fecha_compacta(columna) }}
    {% else %}{{ fecha_dmy2(columna) }}{% endif %} is null
having count(*) > 0
{% if not loop.last %}union all{% endif %}
{% endfor %}
