# Disponibilidad de las ofertas de terceros (dictamen A2)

Las características que agregan ofertas de **otros** proveedores podrían usar información que aún no era pública en la
fecha de decisión `t`. Este documento fija, fuente por fuente y característica por característica, qué fecha se usa
como disponibilidad y por qué, cita la norma que regula cuándo esa información es pública, y acota la sensibilidad
del resultado a retrasarla. Complementa la tabla de atributos del ítem (`disponibilidad_items.md`) para la sección
3.6 del manuscrito.

## Cuándo es pública cada señal (base normativa)

Para los procedimientos del período evaluado (Ley N.º 30225 y su Reglamento, DS 344-2018-EF, con sus modificatorias;
la Nueva Ley General, Ley N.º 32069, rige para convocatorias posteriores):

- **Registro de participantes:** electrónico y gratuito en el SEACE, desde el día siguiente a la convocatoria hasta
  antes del inicio de la presentación de ofertas. **Es confidencial:** la lista de inscritos no es pública durante
  el registro.
- **Apertura de ofertas (acto público):** el comité de selección llama a los participantes en el orden de registro y
  **anuncia el nombre de cada postor y el precio de su oferta**. Es el momento en que la participación y los precios
  se hacen públicos; ocurre en la fecha de presentación/cierre del calendario.
- **Otorgamiento de la buena pro:** tras la calificación, se publica el resultado en el SEACE en la fecha del
  calendario, y debe registrarse en el SEACE el mismo día. Es el momento en que el **ganador** se hace público.

Conclusión: la participación de terceros (quién ofertó) es pública desde la **apertura** (≈ cierre), no desde la
presentación, que es privada; el **resultado** (quién ganó) es público desde la **buena pro**, posterior.

## Fecha de disponibilidad usada, por característica

`conocida_desde = greatest(fecha_presentacion_oferta, cierre_item, fecha_convocatoria) + 1` (dbt/models/silver/
ofertas.sql). Como el cierre es ≥ la presentación, en la práctica `conocida_desde ≈ cierre + 1`.

| Característica | Usa ofertas de | Señal | Fecha pública | Fecha usada | ¿Correcta? |
|---|---|---|---|---|---|
| `p_*`, `x_cubso_*`, `x_grupo_*`, `x_entidad_*`, `x_depto_*`, `x_monto_*` (historial) | el **propio** proveedor | sus propias ofertas | el proveedor las conoce al presentarlas | `cierre + 1` | Sí (defendible: conoce sus ofertas). |
| `i_grupo_ofertas_item`, `i_grupo_proveedores`, `i_entidad_ofertas_item` | **terceros** | participación/competencia | apertura de ofertas (≈ cierre) | `cierre + 1` | Sí: coincide con la apertura. |
| `m0_pop`, `pop_global` | **terceros** | popularidad (participación del último año) | apertura de ofertas (≈ cierre) | `cierre + 1` | Sí: coincide con la apertura. |
| características de *gano* (vía `adjudicaciones`) | terceros | resultado/buena pro | otorgamiento de la buena pro | `conocida_desde` de la adjudicación (= buena pro) | Sí: usa la fecha de la buena pro. |
| `i_bien`, `i_reconvocatoria`, `i_dias_*`, `i_familia`, `i_log_monto`, `i_lima` | — | atributos del ítem | convocatoria | convocatoria | Sí (ver `disponibilidad_items.md`). |

El punto fino que señala A2 —que la participación "aparece después, con el registro de postores o la buena pro"— se
resuelve al distinguir el **registro** (confidencial) de la **apertura** (pública): la fecha usada, `cierre + 1`, se
corresponde con la apertura, no con el registro.

## Límite inclusivo en `c` (entrenamiento as-of)

En la muestra de entrenamiento, tomada as-of el límite `c` del corte (dictamen E3):

- **Candidatos:** solo ítems **cerrados antes de `c`**: `abierto_hasta + 1 <= c`, es decir `abierto_hasta < c`
  (ml/features.py:120).
- **Etiqueta:** ofertas conocidas **hasta `c` inclusive**: `conocida_desde <= c` (ml/features.py:126). Una oferta con
  `conocida_desde = c` sí cuenta; una posterior no es positivo as-of `c` y compite como negativo.

La candidatura as-of el lunes `t` (evaluación) usa ventana inclusiva en ambos extremos: `visible_desde <= t` y
`t <= abierto_hasta` (pipelines/asof.sql). Esta convención debe documentarse en la sección 3.6.

## Sensibilidad a retrasar las señales de terceros

Si, de forma conservadora, se exigiera que la participación de terceros estuviera disponible recién en la **buena
pro** (en vez de en la apertura), el retraso medido entre el cierre del ítem y la buena pro es de **6 días de
mediana** (Q25 = 2, Q75 = 13, Q90 = 30; el 93,8 % de las buenas pro son posteriores al cierre; 465 025 ítems
adjudicados). Como las características de terceros agregan ofertas de los **últimos 365 días**, un retraso de 6 días
solo afecta a las ofertas de la última semana de la ventana, en una fracción de los ítems.

Cota superior con la ablación (`data/experimentos/ablacion`): **eliminar por completo** las familias que contienen
señales de terceros cuesta, sumando los cortes de prueba, 0,0073 [0,0056; 0,0089] de NDCG@10 la familia *item* (que
además incluye atributos propios del ítem, no de terceros) y 0,0025 [0,0010; 0,0038] la familia *popularidad*; en
total ≈ 0,010. Retrasar su disponibilidad 6 días es una perturbación mucho menor que eliminarlas, de modo que su
efecto sobre el NDCG@10 está acotado muy por debajo de 0,010 y no cambia el resultado principal (M2 0,4973, H1).

*(Una medición directa reevaluando M2 con la participación de terceros disponible recién en la buena pro requiere
recomputar esas cinco columnas por lunes; dado el acotamiento anterior y que `cierre + 1` ya coincide con la fecha
pública correcta —la apertura—, se reporta la cota en lugar de la reevaluación completa.)*
