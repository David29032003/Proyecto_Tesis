-- reglas as-of: que se sabia en el lunes t (t = lunes 00:00 hora de Lima, se pasa como fecha).
-- pipelines/plata.py las carga en data/silver/plata.duckdb; las pruebas de tests/temporal las cargan sobre
-- datos de juguete. la fase 2 tiene que usar estas mismas macros para armar candidatos y perfiles.

-- items candidatos (ADR-004): bienes y servicios de procesos competitivos, ya visibles y todavia abiertos.
-- no mira estado_item, fuentes ni adjudicaciones: ser candidato no depende de como termino el proceso (H-12).
create or replace macro items_abiertos(t) as table
    select item_key, candidate_source, source_archivo, source_snapshot
    from items
    where competitivo
      and objeto in ('Bien', 'Servicio')
      and visible_desde <= t::date
      and t::date <= abierto_hasta;

-- marca MYPE en t (ADR-002, H-01): la acreditacion mas reciente anterior a t. si no hay fila, "sin informacion".
create or replace macro mype_asof(t) as table
    select ruc, actor_id, arg_max(condicion, valid_from) as condicion, max(valid_from) as acreditada_desde
    from remype
    where valid_from < t::date
    group by ruc, actor_id;

-- proveedores impedidos de contratar en t (ADR-006). solo vale si t >= sanciones_verificables_desde().
create or replace macro sancionados_asof(t) as table
    select distinct actor_id, codigo, tipo
    from sanciones
    where aplicable
      and fecha_inicio <= t::date
      and (fecha_fin is null or t::date <= fecha_fin);

-- la regla usa los tres listados, asi que es verificable desde la ventana mas corta de los tres
create or replace macro sanciones_verificables_desde() as
    (select max(cobertura_desde) from sanciones_cobertura);

-- lineas del PAC publicadas en t (H-11). antes del primer snapshot no hay nada.
create or replace macro pac_visible(t) as table
    select * from pac_lineas
    where valid_from <= t::date and (valid_to is null or t::date < valid_to);

create or replace macro pac_evaluable_desde() as
    (select min(valid_from) from pac_lineas);

-- interacciones ya conocidas en t (para el historial y los perfiles de la fase 2)
create or replace macro ofertas_conocidas(t) as table
    select * from ofertas where conocida_desde <= t::date;

create or replace macro adjudicaciones_conocidas(t) as table
    select * from adjudicaciones where conocida_desde <= t::date;
