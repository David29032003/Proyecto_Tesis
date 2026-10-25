-- reglas as-of sobre las tablas de oro. se cargan despues de pipelines/asof.sql, cuando ya existen las tablas de
-- oro (duckdb revisa las tablas al crear la macro). ml/features.py y las pruebas usan estas mismas macros.

-- interacciones ya conocidas en t segun la regla de atribucion (ADR-005): 'v1' solo lo hecho con su propio RUC,
-- 'v2' suma lo hecho dentro de un consorcio (con peso 0.5)
create or replace macro interacciones_conocidas(t, regla) as table
    select * from interacciones
    where conocida_desde <= t::date and (attribution_rule = 'v1' or regla = 'v2');

-- candidatos de la consulta (actor, t): los del lunes (reglas de item, ADR-004) menos todos si una regla dura de
-- proveedor no se cumple (rules/v1.yaml)
create or replace macro candidatos_de(actor, t) as table
    select c.* from candidatos c
    where c.lunes = t::date
      and not exists (select 1 from elegibilidad e
                      where e.actor_id = actor and e.lunes = t::date and e.resultado = 'no_cumple');
