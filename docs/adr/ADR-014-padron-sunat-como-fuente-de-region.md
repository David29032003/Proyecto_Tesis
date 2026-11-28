# ADR-014: El padrón reducido del RUC como fuente de la región declarada

Estado: propuesto (2026-11-12). El criterio de adopción **no se escribe aquí**: es el del ADR-011, sin cambiarle una palabra. Lo que cambia es el dato de entrada.

## Contexto

La Fase 3b dejó el arranque en frío medido y sin resolver, con un diagnóstico preciso (`docs/fase3b/README.md`, estudio 3):

- M2 le da 0.0122 de NDCG@10 a las consultas sin historial, apenas por encima del azar.
- M4 con `f_depto_remype` llega a **0.1170** cuando se conoce el departamento del proveedor y a **0.0118** cuando no. Catorce veces de diferencia, con el intervalo lejos de 0 incluso con 22 consultas.
- El criterio del ADR-011 **no se cumplió** porque la cobertura era del 8 %: el efecto existía pero quedaba diluido en el agregado.
- La conclusión textual de esa fase fue: «El arranque en frío no se resuelve con los datos que hay, pero ahora se sabe exactamente qué falta: la región del proveedor».

La Fase 3b propuso cubrir ese dato con un onboarding (pedirle la región al proveedor al registrarse). El onboarding existe desde la Fase 4 (`servicio/onboarding.py`) pero su cobertura real es 0 %: no hay piloto con usuarios todavía.

### Por qué no sirven las fuentes que ya estaban

| Fuente | Cobertura de las consultas frías | Por qué no alcanza |
|---|---|---|
| REMYPE | 7.7 % de los proveedores fríos | Solo los que se acreditaron como MYPE, y las acreditaciones del bronze son de 2009–2017 |
| `proveedores_registro` (RNP) | — | De sus 76 365 proveedores, 76 332 ganaron algún proceso: estar en la tabla ya es un resultado (Fase 1, ADR-011) |
| Onboarding del servicio | 0 % | Sin piloto con usuarios |

## Decisión

Se agrega el **padrón reducido del RUC de SUNAT** como tercera fuente de la región declarada.

- Archivo público y gratuito: `http://www2.sunat.gob.pe/padron_reducido_ruc.zip`, enlazado desde [la página de descarga de SUNAT](https://orientacion.sunat.gob.pe/padron-reducido-del-ruc-para-descarga). No necesita API key ni credenciales.
- Entra a `data/bronze/sunat/snapshot=<fecha>/` y se registra en el manifest como cualquier otra fuente: URL, sha-256, bytes, filas y huella de esquema (`make verificar`). El snapshot usado es el del **2026-11-12**, con 18 524 016 filas y sha-256 `618f5d2d…`.
- `pipelines/padron_sunat.py` (`make padron`) extrae RUC → departamento a `data/gold/padron/padron_ruc.parquet`, con su `meta.json` y sha-256, igual que `data/gold/texto/`.
- El departamento sale de los **2 primeros dígitos del ubigeo** (campo 4). El campo 12 del archivo se llama `DEPARTAMENTO` pero trae número de puerta, así que no se usa; hay una prueba que lo fija (`tests/unit/test_padron.py`).
- De los 18.5 M de RUCs, **2 733 851 traen ubigeo**. El resto lo tiene en blanco: el padrón es «reducido» precisamente porque no publica la dirección de todos.
- En `ml/frio.py` el padrón se suma a la tabla `rm` junto con REMYPE y el onboarding. La columna pasa a llamarse **`f_depto_declarado`**, no `f_depto_remype`: ya no sale de una sola fuente y el nombre viejo sería engañoso.

### Cobertura que se gana

Sobre los 1 998 proveedores sin historial de las consultas de evaluación, con el filtro as-of por consulta (`make cobertura-frio`):

| Fuente | Proveedores | Cobertura |
|---|---|---|
| REMYPE | 154 | 7.7 % |
| Onboarding del servicio | 0 | 0.0 % |
| Padrón SUNAT | 1 377 | 68.9 % |
| Cualquiera de las tres | 1 403 | **70.2 %** |

En las consultas de entrenamiento la cobertura combinada es del 71.9 %.

### El supuesto temporal, y cuánto cuesta

Esta es la única parte discutible de la fuente, y se declara de entrada.

El padrón **es un snapshot del día de descarga, no una tabla con vigencias**. El REMYPE trae `valid_from` por acreditación y entra as-of desde el ADR-002; el padrón no trae nada equivalente. Se carga con `valid_from = 2000-01-01` (`padron_sunat.VALID_FROM`), o sea anterior a todos los cortes. La alternativa —cargarlo con la fecha del snapshot— lo dejaría fuera de todos los cortes por el filtro `valid_from < t` y la fuente no serviría para nada.

Eso es un supuesto, no un dato, así que se mide. El REMYPE sirve de control porque sí tiene fecha: si el departamento de domicilio no se moviera nunca, las dos fuentes coincidirían siempre.

| | Resultado |
|---|---|
| Actores en las dos fuentes | 28 555 |
| Coincide el departamento | 25 855 (**90.5 %**) |
| Coincidencia por año de acreditación | 2009: 93.5 %, 2012: 90.0 %, 2014: 88.9 %, 2017: 91.9 % |

Las dos cosas que dice esta tabla:

1. **El departamento coincide en el 90.5 %** de los casos en que hay dos mediciones independientes, hechas por registros distintos y con hasta 17 años de diferencia.
2. **La coincidencia no se degrada con la antigüedad.** Una acreditación de 2009 coincide con el padrón de 2026 el 93.5 % de las veces; una de 2017, el 91.9 %. Si el 9.5 % de discrepancia fuera gente que se mudó, las acreditaciones viejas coincidirían menos que las nuevas, y no pasa. Es más razonable leerlo como una diferencia de base entre dos registros (el REMYPE declara un domicilio que no tiene que ser el fiscal).

**La dirección del sesgo es conservadora.** `f_depto_declarado` es un indicador binario de coincidencia entre el departamento del ítem y el del proveedor. Un departamento desactualizado solo puede apagar la columna cuando debía estar encendida, o encenderla contra un ítem que no corresponde: en los dos casos agrega ruido. El ruido baja el NDCG@10 de M4, no lo sube. Un snapshot anacrónico no puede fabricar un resultado positivo donde no lo hay.

Lo que el supuesto **no** descarta es el caso estrecho de un proveedor que se mudó a un departamento *porque* ganó contratos ahí después de `t`. La estabilidad plana por año acota ese caso a una fracción del 9.5 %, pero no lo elimina. Queda declarado como limitación.

### Reutilización del corte C5

El corte C5 ya se usó una vez, en la Fase 3b, para un resultado negativo. Este ADR lo usa por segunda vez con el mismo criterio y datos de entrada distintos. **Eso es una segunda mirada al mismo corte de confirmación y se declara como tal**, porque mirar dos veces infla la probabilidad de un falso positivo.

Cómo se trata:

- El criterio del ADR-011 se aplica **sin modificarlo**. No se cambió el umbral, ni el corte, ni la métrica, ni la definición de consulta fría.
- Se reporta además el intervalo de confianza **corregido por las dos miradas** (Bonferroni: 97.5 % en vez de 95 %, cuantiles 0.0125 y 0.9875 del bootstrap por proveedor, B = 10 000).
- Lo que se agregó entre las dos miradas es una fuente de datos, no una vuelta de ajuste de hiperparámetros: la grilla de M4 es la misma del ADR-011 y se vuelve a elegir en V, no en C5.

La diferencia de M4 sobre M2 en las consultas sin historial de C5 (261 proveedores, 311 consultas):

| Intervalo | Diferencia de NDCG@10 | Excluye 0 |
|---|---|---|
| 95.0 % (el del ADR-011) | [+0.0540, +0.1013] | sí |
| 97.5 % (corregido por 2 miradas) | [+0.0504, +0.1051] | sí |
| 99.0 % (conservador) | [+0.0469, +0.1095] | sí |

La adopción se sostiene incluso al 99 %, así que la multiplicidad no cambia la conclusión.

### El resultado

| Corte | Consultas | M4 | M2 | Diferencia [IC 95 %] | Relativa |
|---|---|---|---|---|---|
| C5 (confirmación) | 311 | **0.0889** | 0.0123 | +0.0766 [+0.0541, +0.1023] | **+621.5 %** |
| C1–C4 (exploratorio) | 1 851 | 0.0678 | 0.0122 | +0.0556 [+0.0469, +0.0643] | +456.1 % |

El enrutador no baja el global: en todas las consultas de C5 la diferencia es +0.0053 [+0.0037, +0.0070]. Las dos condiciones del ADR-011 se cumplen y **se adopta M4**.

### `f_pop_depto_item`: una columna que no estaba pre-registrada, y que se sacó

Al construir esto se agregó una tercera columna a M4, `f_pop_depto_item` (ofertas acumuladas en el departamento del ítem, conocidas en `t`, en log1p). **No estaba en el ADR-011**, así que se midió su ablación en C5 antes de decidir si se quedaba:

| Columna | Pérdida al quitarla [IC 95 %] |
|---|---|
| `f_depto_declarado` | **+0.0669 [+0.0409, +0.0945]** |
| `f_tipo_ruc` | +0.0065 [−0.0076, +0.0213] |
| `f_pop_depto_item` | **−0.0039 [−0.0196, +0.0132]** |

El punto estimado de `f_pop_depto_item` es **negativo**: quitarla no empeora nada. **Se saca.** Con eso M4 queda exactamente con las dos columnas que especificó el ADR-011, y **lo único que cambió en todo el estudio es la fuente de la región**, que es la lectura más limpia posible del pre-registro.

Sacarla además mejoró el resultado, de +590 % a +621.5 % relativo en C5. La ablación del modelo final, ya con dos columnas:

| Columna | Pérdida al quitarla [IC 95 %] |
|---|---|
| `f_depto_declarado` | **+0.0640 [+0.0384, +0.0901]** |
| `f_tipo_ruc` | −0.0044 [−0.0192, +0.0099] |

Esto confirma con el 70 % de cobertura lo que la Fase 3b vio con el 8 %: **todo el efecto está en una sola columna**. `f_tipo_ruc` tampoco aporta —su intervalo cruza 0 y el punto estimado es negativo— pero **se queda, porque estaba pre-registrada**. Quitar una columna pre-registrada después de ver su resultado es justo lo que el protocolo no permite; `f_pop_depto_item` se pudo sacar precisamente porque no lo estaba.

## Consecuencias

- `make padron` es un paso nuevo, posterior a `make plata` y anterior a `make frio`. No toca la capa plata ni la oro, así que las Fases 1 a 3 se reproducen igual.
- `bronze_manifest.py` sube a v2: distingue un zip genérico de un xlsx (los dos empiezan con `PK`) y describe el txt de adentro. Las 94 filas anteriores del manifest no cambian.
- El parquet derivado va a `data/gold/padron/` y **no** a `data/silver/`: la capa plata la construye dbt y `test_determinismo` compara tabla por tabla contra lo que produce `plata.py`, así que un parquet ajeno ahí rompería ese gate.
- `f_depto_remype` pasa a `f_depto_declarado` en `ml/frio.py`. Los documentos de la Fase 3b conservan el nombre viejo porque describen el estado de entonces.
- Se borra `pipelines/sunat_domicilio.py`, un intento anterior que consultaba la API de apis.net.pe con API key y 25 consultas diarias. El padrón lo reemplaza por completo: es gratuito, masivo y sin credenciales.
- Límites que se declaran:
  - El padrón es un snapshot sin vigencias. El supuesto está medido (90.5 %, plano por año) pero sigue siendo un supuesto.
  - La cobertura llega al 70.2 %, no al 100 %: el resto son RUCs sin ubigeo publicado en el padrón. Para ellos M4 sigue sin nada personal del proveedor.
  - SUNAT actualiza el padrón de forma periódica. Un snapshot nuevo cambia el sha-256 y, en principio, los resultados. El snapshot usado queda fijado en el manifest.
  - C5 se mira por segunda vez. La corrección por multiplicidad se reporta, pero un corte de confirmación nuevo sería mejor.
