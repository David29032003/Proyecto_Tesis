# Fase 0: respuestas a las cuatro dudas temporales

Verificado con los archivos de `data/bronze/`: snapshot del 2026-10-02 (PAC, convocatorias, adjudicaciones, ofertantes, proveedores, entidades, REMYPE) y snapshot del 2026-10-18 (desiertos, nulos, integrantes de consorcios y sanciones). También revisé el portal CONOSCE de datos abiertos el 11 y el 18 de octubre. El código que respalda cada cifra está en `notebooks/02_eda_fase0_fuentes.ipynb`, sección 5.

## 1. ¿El PAC trae versiones históricas o solo la última?

Solo la última. Cada archivo anual trae el estado actual del plan de cada entidad.

- Cada proceso aparece una sola vez, con el número de versión que lo dejó como está y la fecha de esa versión. Ningún proceso aparece en dos versiones.
- No se puede saber cómo era un proceso antes de una modificación ni qué procesos se quitaron del plan.
- La fecha de la versión no es la fecha en que el proceso entró al plan. En el 6.9 % de los procesos que pude enlazar con su convocatoria (228 mil), la convocatoria ocurrió antes de la fecha de la versión que muestra el PAC. Pasa en el 1.2 % de los procesos de la versión 1 y en el 8.7 % de las versiones posteriores.
- Desde 2020 la fecha de publicación viene redondeada al día 1 del mes (100 % de los casos). En 2018 y 2019 trae el día exacto.

Consecuencia (H-11): no se puede reconstruir qué PAC era visible en una fecha pasada. Para el Producto A la historia solo empieza a existir desde ahora, si se guarda un snapshot del PAC cada mes. Los periodos anteriores son no evaluables.

## 2. ¿El REMYPE trae fecha de corte o historial de categorías?

No trae ninguna de las dos cosas de forma explícita.

- Son dos PDF exportados desde Excel. Uno cubre acreditaciones del 28/10/2008 al 30/12/2016 (277 175 registros). El otro se titula "Relación de Empresas Acreditadas de enero a diciembre 2017" (37 167 registros). Se generaron el 19 de julio y el 6 de agosto de 2018.
- La fecha de corte no está escrita; se deduce del título y de las fechas.
- Las columnas son RUC, razón social, ubicación, fecha de solicitud, fecha de acreditación y condición (micro o pequeña). No hay fecha de baja ni fecha de cambio de categoría.
- Cada RUC aparece prácticamente una vez: de 314 321 RUC, solo 21 tienen más de un registro y 5 tienen dos condiciones distintas.
- No existe descarga masiva del REMYPE actual. El MTPE publica los cambios de categoría y los retiros como resoluciones directorales sueltas, y la consulta del registro vigente es por RUC.
- No se registró la URL de donde se bajaron estos PDF.

Consecuencia (H-01): la marca MYPE solo puede usarse como "acreditada desde la fecha de acreditación" (valid_from, sin valid_to) y solo para empresas acreditadas entre 2008 y 2017. Para 2018–2026 queda como limitación declarada.

## 3. ¿El dataset de convocatoria incluye solo procesos adjudicados? ¿Se pueden bajar desiertos y nulos?

Sí, solo adjudicados. Desiertos y nulos ya están descargados.

- Todos los ítems de convocatoria están Contratados (96.6 %), Consentidos (2.5 %) o Adjudicados (0.8 %). No hay ninguno desierto, nulo, cancelado ni en marcha. La nota "¡Importante!" del portal dice lo mismo (ver `evidencia_portal/`).
- El 11 % de las convocatorias son segundas o posteriores (la nomenclatura termina en -2, -3, ...). En el archivo de convocatorias solo el 5.5 % de ellas tiene visible su convocatoria anterior.
- Desiertos (121 053 ítems) y nulos (51 399 ítems), de 2018 a 2026, están en `data/bronze/desiertos/` y `data/bronze/nulos/`, snapshot 2026-10-18.
  - Tienen las mismas columnas que la convocatoria y estado "Desierto" o "Nulo".
  - Casi no se cruzan con las convocatorias adjudicadas (0.07 % y 0.16 % de ítems en común). Son ítems que faltaban.
  - Con ellos, la convocatoria anterior de una reconvocatoria queda visible en el 97.7 % de los casos (antes 5.5 %).
  - Aportan cerca de 3 de cada 10 ítems abiertos en una semana: la mediana de ítems de bienes y servicios abiertos cada lunes pasa de 1 824 a 2 575.

Consecuencia (H-12): la fuente de candidatos ya puede ser convocatorias + desiertos + nulos. Lo cancelado y lo que seguía en marcha al corte siguen sin estar en ninguna fuente; es el sesgo residual que se declara.

## 4. ¿RNP y sanciones se pueden descargar de forma masiva?

Sanciones sí. RNP solo en parte.

**Sanciones** (en `data/bronze/sanciones/`, snapshot 2026-10-18):

- Son tres CSV: inhabilitación del Tribunal (9 885 filas), multa (4 124) e inhabilitación por mandato judicial (24). Vienen en Windows-1252, separados por `|`, con fechas `aaaammdd`, y cada uno trae su propia fecha de corte (1, 3 y 10 de octubre de 2026). El portal dice que se actualizan cada semana.
- **Corrección a lo que respondí antes.** El PDF "Características de esta data" dice que son listados de sanciones vigentes, y así lo había anotado. Pero los archivos también traen sanciones ya terminadas. En inhabilitación, 6 681 de 9 885 filas ya terminaron y solo 3 204 siguen vigentes (incluidas 1 110 sin fecha de fin). Lo que realmente hay es una **ventana móvil de 4 años**: en los tres archivos, la sanción terminada más antigua acaba justo 4 años antes de la fecha de corte.
- Por eso se puede saber si un proveedor estaba sancionado en cualquier fecha desde octubre de 2022. Para fechas anteriores faltan las sanciones que terminaron fuera de la ventana. Además, según el mismo PDF, el Tribunal puede anular o suspender sanciones, y esas desaparecen del listado sin dejar rastro.
- Los datos son coherentes: solo el 0.04 % de las ofertas con RUC se hizo mientras el proveedor estaba inhabilitado.
- Un tercio de las filas son personas naturales (RUC 10) con su nombre, así que son datos personales (H-09).

**RNP:**

- El portal solo publica de forma masiva la "Conformación jurídica": socios, representantes y administradores de proveedores con RNP vigente, en un CSV con el estado actual.
- No hay descarga masiva de la vigencia de la inscripción, de los capítulos (bienes, servicios, ejecutor y consultor de obras) ni de la capacidad de contratación. Eso se consulta por RUC en la constancia del RNP.
- La conformación jurídica **no se descargó a propósito**: solo tiene datos personales y ningún ADR la usa. Lo más cercano en bronze es la columna REGISTRO del archivo de proveedores, que solo existe para los que ganaron.

Consecuencia (H-05): la inhabilitación sí puede usarse como regla dura de elegibilidad para decisiones desde octubre de 2022, que cubre validación (2025) y prueba (2026). Antes de esa fecha no es verificable. La vigencia del RNP no es verificable as-of en ningún periodo (ver ADR-006).

## Integrantes de consorcios

En el EDA anterior dije que no había lista de integrantes. Existe, en el módulo "Proveedores y Consorcios", y ya está en `data/bronze/consorcios/` (snapshot 2026-10-18).

- Son 210 140 filas: 100 837 consorcios con una mediana de 2 integrantes (máximo 90). El 99.8 % de los RUC de integrantes pasa el dígito verificador.
- Solo trae los consorcios que **ganaron**: cubre el 99.9 % de las adjudicaciones a consorcios, pero solo el 36 % de las ofertas de consorcios. De los consorcios que perdieron no se sabe quiénes los formaban.

Consecuencia (ADR-005): la tabla puente sirve completa para "ganó" y solo en parte para "postuló".

## Lo que no se descargó

Todo lo que pedía la Fase 0 ya está en bronze, salvo:

- La conformación jurídica del RNP, por decisión: tiene datos personales y no se usa.
- El historial del PAC y de las sanciones, que no existe en el portal. Se construye desde ahora, guardando un snapshot de ambos cada mes.
