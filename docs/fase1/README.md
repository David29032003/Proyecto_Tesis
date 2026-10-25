# Fase 1: bronze y plata temporal

Fecha: 2026-10-24. Sigue la hoja de ruta del informe de auditoría (sección 12): ingesta idempotente, hashes, contratos, REMYPE as-of, PAC versionado, identidad y consorcios. El gate de salida es "reprocesamiento determinista y pruebas temporales verdes".

## Cómo correrlo

```
pip install -r requirements.lock
make verificar          revisa que bronze no haya cambiado (sha-256 contra el manifest)
make ingesta            bronze -> staging (~7 min la primera vez; después solo rehace lo que cambió)
make plata              staging -> plata, con pruebas de dbt y contratos (~2.5 min)
make test               pruebas rápidas (~30 s)
make test-determinismo  reconstruye todo desde bronze en una carpeta temporal y compara (~10 min)
```

Sin `make` se corre lo mismo con `python pipelines/<script>.py` (ver el `Makefile`).

## Capas

```
data/bronze/<fuente>/snapshot=<fecha>/   originales, solo lectura (fase 0)
data/staging/<fuente>/snapshot=<fecha>/  un parquet por archivo, todas las columnas como texto, y un .json con lo que entró y salió
data/silver/<tabla>.parquet              11 tablas de plata
data/silver/plata.duckdb                 vistas sobre esos parquet y las reglas as-of
data/silver/_corridas/<run_id>.json      registro de cada corrida
```

Nada de `data/` se versiona. En git están el código, los contratos y los manifests.

## 1. Ingesta y contratos de fuente

Cada fuente tiene un contrato en `contracts/sources/<fuente>.yaml` con las huellas de esquema aceptadas, los renombres entre años, las columnas, el formato de cada fecha, el patrón de cada código y qué columnas tienen datos personales. `pipelines/ingesta.py` revisa cada archivo contra el manifest y contra su contrato, y si algo no calza se detiene y dice qué fue.

- Antes de abrir un archivo se revisa su tipo real, su tamaño, que el zip no tenga rutas raras ni una compresión exagerada, y que el CSV se pueda leer en su codificación sin errores (H-13).
- **Idempotente:** la segunda corrida da "sin cambios" en los 78 archivos de datos. Forzar la reconstrucción da exactamente los mismos bytes.
- La primera corrida con los contratos se detuvo en cosas reales, que ahora están declaradas en los contratos:
  - Hay postores, integrantes y sancionados con un código con letra (`L0000005702`, `X0546340059`) en vez de RUC. Son proveedores no domiciliados.
  - Una entidad inactiva viene con RUC `*`.
  - Hay montos escritos como `0E-10`.
  - Una oferta de 2020 trae `ESVICSAC` (un nombre) en vez del RUC. Quedó como excepción revisada y en plata se marca como inválida.
- **REMYPE:** revisé el parser del EDA. Cuando la razón social es larga, el PDF pega el RUC al final de la misma línea, y cuando el distrito es largo pega la fecha. El parser del EDA perdía 1 762 registros por eso. Ahora se leen todos: 278 937 del primer PDF y 37 167 del segundo, y se compara con el número de registro que trae el propio PDF.
- Corrección a la Fase 0: las acreditaciones empiezan el 15/10/2009, no en 2008. Lo de 2008 son fechas de solicitud.

## 2. Tablas de plata

Los modelos están en `dbt/models/silver/`. El contrato de cada tabla (grano, llave, fuentes, regla temporal, tipo y nulos de cada columna) está en `dbt/models/silver/_silver.yml`. dbt corre sus pruebas con ese archivo, y Pandera (`pipelines/contratos.py`) arma sus esquemas desde el mismo archivo.

| Tabla | Grano | Filas |
|---|---|---|
| items | un ítem convocado: convocatorias + desiertos + nulos | 706 214 |
| ofertas | un postor en un ítem | 1 691 985 |
| adjudicaciones | un ganador de un ítem | 543 804 |
| actores | un código de proveedor, consorcio o no domiciliado | 421 776 |
| consorcio_integrantes | un integrante de un consorcio en un año | 210 140 |
| proveedores_registro | un proveedor, tipo de registro y año | 360 586 |
| remype | una acreditación (RUC, fecha, condición) | 316 099 |
| pac_lineas | una línea del PAC en un periodo de snapshots | 1 879 783 |
| sanciones | una sanción que impide contratar | 14 011 |
| sanciones_cobertura | desde cuándo está completo cada listado | 3 |
| entidades | una entidad contratante | 3 364 |

Lo que hace plata con los datos:

- Convierte los tipos: números, fechas en sus cuatro formatos y n.º de ítem como entero. Este último era necesario porque un archivo trae `1.0000000000` y otro `1`; como texto, solo el 19 % de las ofertas cruzaba con su ítem, y como entero cruza el 98.6 %.
- Repara el texto con `¿`: se recupera el 97.9 % de las palabras dañadas (`pipelines/reparar_texto.py`). La descripción original se guarda al lado.
- Clasifica los 51 tipos de proceso en familias y marca si son competitivos (`dbt/seeds/familias_proceso.csv`, con la misma regla del EDA).
- Quita los nombres de personas: ninguna tabla de plata tiene `POSTOR`, `PROVEEDOR`, `MIEMBRO` ni el nombre de los sancionados. Pandera revisa que cada tabla tenga exactamente las columnas de su contrato.
- Cada fila guarda de qué archivo, snapshot y fila de bronze salió, y el sha-256 de ese archivo.
- No corrige en silencio: lo raro se marca. Por ejemplo, las 48 sanciones con fin antes del inicio tienen `fechas_invertidas = true`.

dbt corre 186 pruebas (unicidad, nulos, valores permitidos, relaciones, fechas que no se pudieron leer, cruces entre tablas y vigencias) y Pandera valida las 11 tablas. Todas pasan.

## 3. Reglas de tiempo

Están en un solo archivo, `pipelines/asof.sql`, como macros de DuckDB. `make plata` las carga en `plata.duckdb` y las pruebas las cargan sobre datos de juguete. La Fase 2 tiene que usar estas mismas macros. El lunes `t` es el lunes a las 00:00, hora de Lima.

- `items_abiertos(t)` (ADR-004, H-12): bienes y servicios de procesos competitivos con `visible_desde <= t <= abierto_hasta`.
  - `visible_desde` es el día siguiente a la convocatoria y `abierto_hasta` es el día de presentación de ofertas.
  - Es la lectura a nivel de día de la regla del ADR-004 (`fecha_convocatoria <= t < fecha_presentacion`). Como las fechas no traen hora, un ítem convocado el mismo lunes no se conocía a las 00:00, y uno que cierra el lunes todavía se puede ofertar ese día.
  - La mediana es de 2 508 candidatos por lunes; con la fórmula literal sería 2 478. **Hay que confirmarlo con el asesor.**
  - No mira el estado del ítem ni las adjudicaciones.
- `mype_asof(t)` (ADR-002, H-01): la acreditación más reciente con `valid_from < t`. Si un RUC no aparece, es "sin información".
- `sancionados_asof(t)` (ADR-006): `fecha_inicio <= t <= fecha_fin`, o sin fin. Solo es verificable desde el 2022-10-10 (`sanciones_verificables_desde()`).
- `pac_visible(t)` (H-11): las líneas publicadas en `t`. Antes del 2026-10-02 no hay nada (`pac_evaluable_desde()`). Cuando entre un snapshot nuevo del PAC, las líneas que cambiaron o se quitaron quedan con `valid_to`.
- `ofertas_conocidas(t)` y `adjudicaciones_conocidas(t)`: solo interacciones con `conocida_desde <= t`.
  - Una oferta se conoce el día siguiente a la fecha más tardía entre su presentación y el cierre del ítem.
  - Una buena pro se conoce el día siguiente a su fecha.
  - En ambos casos el piso es el día siguiente a la convocatoria.

Para la Fase 2: `candidate_source`, `estado_item` y `fuentes` de `items`, y todo `proveedores_registro`, salen del resultado de los procesos. Sirven para trazar de dónde viene cada candidato, pero no pueden entrar como feature.

## 4. Identidad y consorcios

- Cada código tiene un `actor_id` interno: `a` seguido de 16 caracteres del sha-256 del código (ADR-002). Es estable entre corridas, pero es un seudónimo y no una anonimización: quien tenga la lista de RUC lo puede recalcular.
- Tipos de actor: 136 974 proveedores con RUC (87 010 personas jurídicas y 49 964 naturales), 276 287 consorcios, 8 482 no domiciliados y 33 códigos inválidos. Solo los proveedores con RUC pueden ser usuarios del recomendador.
- Corrección al ADR-002: solo 7 RUC de proveedor fallan el dígito verificador. El 4 % que no lo pasaba en la Fase 0 eran códigos de no domiciliados (`L...`, `99...`), que tienen 11 caracteres pero no son RUC.
- `consorcio_integrantes` es la tabla puente del ADR-005. La regla de atribución (v1: la oferta del consorcio no cuenta para sus integrantes) se aplica en oro, en la Fase 2.
- 35 231 de los 136 974 proveedores (26 %) aparecen en el REMYPE.

## 5. Pruebas

- `tests/unit/`: ingesta (contratos, validación de archivos, parser del REMYPE, idempotencia, bronze alterado) y manifest (detecta un byte cambiado o un archivo borrado). Usan archivos de juguete y no tocan `data/bronze`.
- `tests/temporal/test_asof_juguete.py`: casos borde de cada regla, por ejemplo un ítem convocado el mismo lunes, uno que cierra el lunes, una acreditación del mismo lunes o una sanción que termina el domingo. La tabla de ítems de juguete no tiene columnas de resultado: si una regla las usara, la prueba fallaría.
- `tests/temporal/test_asof_datos_reales.py`: recorre los 400 lunes de 2019 a 2026 sobre la plata real.
  - Ningún candidato está fuera de su ventana, ninguna acreditación ni sanción es posterior a `t`, y el PAC no aparece antes del primer snapshot.
  - Si se cambian todos los resultados (estado, fuentes, se borran las adjudicaciones), los candidatos son los mismos.
- `tests/integracion/test_determinismo.py`: reconstruye todo desde bronze en una carpeta temporal y compara la huella de contenido de cada tabla. La huella es la cantidad de filas más la suma del hash de cada fila, así que no depende del orden.

Resultado del 2026-10-24: la reconstrucción desde bronze (ingesta, texto, dbt y contratos en una carpeta temporal, 9 min 23 s) dio las 11 tablas con el mismo contenido. Además los parquet salieron idénticos byte a byte. El resumen queda en `data/silver/_corridas/determinismo.json`.

Cada corrida de `make plata` deja en `data/silver/_corridas/<run_id>.json`: el commit de git y si había cambios sin commit, las versiones de Python, DuckDB, dbt y Pandera, el sha-256 del manifest, el de cada parquet de staging, el resultado de las pruebas y la huella de cada tabla de plata (H-07).

## Gate de salida

| Punto del informe | Estado |
|---|---|
| Ingesta idempotente | Sí: segunda corrida sin cambios en los 78 archivos; forzarla da los mismos bytes |
| Hashes | Sí: sha-256 de cada archivo de bronze contra el manifest en cada ingesta; cada fila de plata guarda el de su archivo |
| Contratos | Sí: de fuente (`contracts/sources/`) y de plata (`_silver.yml`, con dbt y Pandera); la ingesta falla si cambia el esquema o la codificación |
| REMYPE as-of | Sí: `remype` con `valid_from`, `valid_to` y `observed_at`, y `mype_asof(t)` |
| PAC versionado | Sí: `pac_lineas` con `valid_from` y `valid_to` por snapshot; no evaluable antes del 2026-10-02 |
| Identidad | Sí: `actores` con `actor_id`, tipo de actor y dígito verificador |
| Consorcios | Sí: `consorcio_integrantes` (tabla puente) |
| Reprocesamiento determinista | Sí: reconstruir desde bronze da las 11 tablas iguales, en contenido y en bytes |
| Pruebas temporales verdes | Sí: 15 pruebas temporales, más 186 de dbt y 11 contratos de Pandera |

## Hallazgos nuevos

1. **La cola de 2026 está incompleta.** Desde junio de 2026 bajan los candidatos que vienen de convocatorias, y desde el 17/08/2026 no queda ninguno. El archivo de convocatorias solo trae procesos adjudicados, y al corte del 30/09 los convocados en los últimos meses todavía no se adjudicaban. En esas semanas solo quedan los desiertos y nulos, así que el embargo del ADR-004 tiene que ser de unos 3.5 meses antes del corte, no de unas semanas. Esto recorta el periodo de prueba de 2026 a enero–mayo. Se define en la Fase 2.
2. **El cierre de muchas ofertas es posterior al que trae la convocatoria.** El archivo de ofertantes trae su propia fecha de presentación, que el EDA no usaba. En el 22.6 % de las ofertas es posterior al cierre que trae la convocatoria (mediana: 7 días), probablemente por prórrogas. Para la ventana de candidatos se usa la fecha de la convocatoria, que es la que se conocía al convocar. Para saber cuándo se conoce una oferta se usa la más tardía de las dos.
3. **El PAC repite el ítem por lugar de entrega.** La llave del EDA (año, RUC de entidad, referencia, ítem) se repite porque una entidad con un mismo RUC tiene varias unidades ejecutoras, y porque un mismo ítem tiene una línea por cada lugar de entrega (ubigeo). Por eso `pac_lineas` usa el código de entidad y el contenido de la línea.
4. **Hay ítems en dos fuentes.** 170 ítems están en convocatorias y además en desiertos o nulos (por ejemplo "Consentido" en una y "Desierto" en la otra, con las mismas fechas). Quedan una vez en `items` y la columna `fuentes` dice dónde aparecen.
5. **Vigencia del registro en proveedores.** Los archivos de proveedores de 2018 y 2019 traen fechas de inicio y fin de vigencia del registro, y los de 2020–2026 no. Están en `proveedores_registro`, pero solo para los que ganaron y solo esos dos años, así que no cambian lo decidido en el ADR-006.
6. **Sanciones con fechas invertidas.** 48 sanciones (0.3 %) vienen con la fecha de fin antes de la de inicio, casi siempre por un día. Una judicial tiene las dos fechas cruzadas. No se corrigen: con la regla de vigencia no impiden contratar en ninguna fecha.
7. **Montos en moneda extranjera.** El 2.3 % de los ítems está en otra moneda (sobre todo dólares). Plata guarda el monto y la moneda, pero solo llena `monto_referencial_soles` cuando el monto ya está en soles. No hay tipo de cambio en las fuentes.

## Lo que queda como limitación o pendiente

- Siguen las limitaciones de la Fase 0 (`docs/fase0/README.md`).
- El informe sugiere Python 3.12. El proyecto corre en 3.10.11, que es el de la laptop, y las versiones quedan fijas en `requirements.lock`.
- No hay CI hospedado porque el repositorio es local, así que las pruebas se corren con `make test`. El SBOM, el escaneo de secretos y el análisis de dependencias (H-13) quedan para antes de exponer algo (Fase 4). En esta fase se cubrió la validación de archivos de entrada y el lockfile.
- La regla de respaldo de 1 700 UIT (ADR-002) se calcula con las adjudicaciones conocidas en `t`, así que va en el perfil as-of de la Fase 2.
- Para que el PAC y las sanciones tengan historia hay que seguir guardando un snapshot cada mes (`make verificar` y `make ingesta` después de cada descarga).
