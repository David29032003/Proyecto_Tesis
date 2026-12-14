# Política de disponibilidad por atributo del ítem (dictamen A1, paso 1)

Las reglas *as-of* reconstruyen qué se sabía el lunes de decisión `t`. Para cada atributo del ítem se distinguen
cuatro fechas:

- **Ocurrencia:** cuándo el hecho sucede en el mundo (p. ej. la convocatoria se publica).
- **Vigencia:** ventana en que el valor es el vigente.
- **Captura:** cuándo lo registró nuestra descarga (el `snapshot` de bronze: convocatorias 2026-10-02; nulos y
  desiertos 2026-10-18).
- **Disponibilidad pública:** desde cuándo un tercero podía conocer el valor en SEACE/CONOSCE.

El `snapshot` es muy posterior a las decisiones reconstruidas (2023–2026). Por eso la garantía temporal no es "el
dato se capturó antes de `t`", sino "el valor que usamos es el que regía en `t` según las fechas reconstruidas de
cada fuente". Esta es la formulación que debe reemplazar a las afirmaciones absolutas del manuscrito (pp. 5, 6, 31,
33, 50, 53): **las características respetan las fechas de disponibilidad reconstruidas**, no "ninguna mira el futuro".

## Atributos usados en la candidatura o en las características

| Atributo (silver) | Usa en | Ocurrencia | ¿Puede cambiar tras `t`? | Tratamiento as-of | Riesgo residual |
|---|---|---|---|---|---|
| `fecha_convocatoria` → `visible_desde` | candidatura (ADR-004) | publicación de la convocatoria | No | `visible_desde = fecha_convocatoria + 1` | Ninguno: la fecha de convocatoria no se revisa. |
| `fecha_presentacion` → `abierto_hasta` | candidatura; `i_dias_restantes`, `i_dias_visible` | cronograma de la convocatoria | Sí, por integración de bases (`fecha_integracion_bases`) | Se usa la fecha de presentación de la captura | Una prórroga posterior a `t` alarga la ventana; el ítem puede quedar visible más días de los que correspondían. Acotado por los ítems multi-versión (ver `incidencia_items.md`). |
| `descripcion_item`, `descripcion_proceso` | texto TF-IDF (`x_texto_cos`), BM25 | redacción de la convocatoria | Sí, por edición en integración de bases | Texto de la captura | Una edición posterior a `t` no es reconstruible desde una sola captura. Declarado como limitación. |
| `cubso` (`CODIGOITEM`) | grupo de rubro, `x_cubso_*`, `x_grupo_*` | clasificación del ítem | Excepcional (1 ítem en los datos) | Valor de la captura | Despreciable. |
| `monto_referencial` | `i_log_monto`, `x_monto_*` | valor referencial de la convocatoria | Sí, por integración de bases | Valor de la captura | Acotado por los ítems multi-versión. |
| `codigo_entidad`, `entidad_ruc` | `i_entidad_*`, `x_entidad_*` | convocante | No | Valor de la captura | Ninguno (0 ítems difieren). |
| `estado_item` | — (no entra en candidatura ni en features) | evoluciona (convocado → adjudicado/nulo/desierto) | Sí | No se usa para rankear | Ninguno sobre el ranking: la candidatura ignora el estado (ADR-004, H-12). |

## Qué sí se midió y qué no

- **Medible (ver `incidencia_items.md`):** cuando un ítem aparece en más de una fuente con atributos distintos, la
  versión que `silver` conserva puede diferir de la alternativa. Incidencia: 175 de 706 215 ítems (0,025 %); entre
  los candidatos evaluados, 0 a 16 por corte (C5, exploratorio, 79).
- **No medible con las capturas actuales:** que una única captura tardía refleje el estado **final** de un atributo
  que se revisó dentro de la misma fuente después de `t` (una descripción editada, un cierre prorrogado). No existe
  una captura histórica de la convocatoria en `t`, de modo que esta parte queda **declarada como limitación**, no
  cuantificada. La sensibilidad del resultado a una política conservadora acota su efecto (ver
  `sensibilidad_items.md`).

## Política conservadora (para la prueba de sensibilidad, A1 paso 3)

Para acotar el efecto se reevalúan M1 y M2 bajo la política conservadora **"excluir de los candidatos los ítems con
más de una versión cuyos atributos difieren"**. Es el peor caso razonable: retira por completo los ítems cuyo valor
en `t` es dudoso, en lugar de intentar adivinar su versión antigua. Se reporta la diferencia pareada de NDCG@10 con
intervalo por proveedor frente a la evaluación publicada.
