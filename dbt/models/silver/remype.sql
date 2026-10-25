-- marca MYPE como atributo con vigencia (ADR-002, H-01).
--   valid_from  = fecha de acreditacion en el REMYPE
--   valid_to    = vacio: el REMYPE no informa bajas ni cambios de categoria
--   observed_at = primer snapshot en que se vio el registro
-- el join as-of (pipelines/asof.sql) solo cuenta como MYPE si valid_from < t. no estar en el REMYPE
-- significa "sin informacion", no "no MYPE".

with base as (
    select
        RUC as ruc,
        CONDICION as condicion,
        {{ fecha('FECHA_SOLICITUD') }} as fecha_solicitud,
        {{ fecha('FECHA_ACREDITACION') }} as fecha_acreditacion,
        DEPARTAMENTO as departamento,
        _archivo, _snapshot, _fila
    from {{ ref('stg_remype') }}
),

unicos as (
    select *, min(_snapshot) over (partition by ruc, fecha_acreditacion, condicion) as primer_snapshot
    from base
    qualify row_number() over (partition by ruc, fecha_acreditacion, condicion order by _snapshot, _archivo, _fila) = 1
)

select
    u.ruc || '|' || u.fecha_acreditacion || '|' || u.condicion as remype_key,
    u.ruc,
    {{ actor_id('u.ruc') }} as actor_id,
    u.condicion,
    u.fecha_solicitud,
    u.fecha_acreditacion as valid_from,
    null::date as valid_to,
    u.primer_snapshot::date as observed_at,
    u.departamento,
    'REMYPE (MTPE), pdf exportado en 2018' as fuente,
    u._archivo as source_archivo,
    m.sha256 as source_sha256
from unicos u
left join {{ ref('stg_manifest') }} m on m.archivo = u._archivo and m.snapshot = u._snapshot
order by u.ruc, u.fecha_acreditacion
