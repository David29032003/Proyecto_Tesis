-- Seleccion de la muestra de ENTRENAMIENTO, as-of el limite del corte (dictamen del Entregable 3, punto 1).
--
-- Se carga DESPUES de pipelines/asof.sql (necesita la macro items_abiertos y las tablas silver ofertas, actores,
-- adjudicaciones). Lo cargan pipelines/oro.py y la regresion tests/temporal/test_muestreo_asof.py, no los loaders
-- de esquema reducido (features.py, dos_torres.py, test_asof_juguete, test_reglas): esos no arman la muestra.
--
-- El problema que corrige: la muestra de entrenamiento no puede mirar el futuro. Una oferta que recien se conoce
-- despues del limite del corte c no puede decidir quien entra al cupo de 200 actores ni al de 100 pares. Antes se
-- contaba con todas las ofertas y se filtraba por corte despues, cuando el desplazamiento ya habia ocurrido.

-- actores activos en el lunes t contando SOLO las ofertas conocidas hasta d. para entrenar, d = inicio del corte
-- (ADR-010); para evaluar, d = fecha del snapshot (la etiqueta observada es la verdad, el modelo no la ve). una
-- oferta con conocida_desde = d entra (<=); una posterior no. ganadas tambien se cuenta as-of d.
create or replace macro activos_asof(t, d) as table
    select o.postor_actor_id as actor_id,
           count(distinct o.item_key) as n_positivos,
           count(distinct adj.item_key) as n_ganados
    from items_abiertos(t) a
    join ofertas o using (item_key)
    join actores ac on ac.actor_id = o.postor_actor_id and ac.ruc_valido
    left join adjudicaciones adj on adj.item_key = o.item_key
                                 and adj.ganador_actor_id = o.postor_actor_id
                                 and adj.conocida_desde <= d::date
    where o.tipo_postor = 'proveedor'
      and o.conocida_desde <= d::date
    group by 1;

-- etiqueta de cada par (actor, item) del lunes t conocida hasta d: positivo si el actor oferto a ese item con
-- conocida_desde <= d, con la fecha en que se supo. un item ofertado solo despues de d NO es positivo as-of d,
-- asi que compite por el cupo de negativos como cualquier otro (no entra con pase libre).
create or replace macro etiquetas_asof(t, d) as table
    select o.postor_actor_id as actor_id, o.item_key,
           max((adj.item_key is not null)::integer) as gano,
           min(o.conocida_desde) as oferta_conocida_desde
    from items_abiertos(t) a
    join ofertas o using (item_key)
    join actores ac on ac.actor_id = o.postor_actor_id and ac.ruc_valido
    left join adjudicaciones adj on adj.item_key = o.item_key
                                 and adj.ganador_actor_id = o.postor_actor_id
                                 and adj.conocida_desde <= d::date
    where o.tipo_postor = 'proveedor'
      and o.conocida_desde <= d::date
    group by 1, 2;
