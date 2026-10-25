# Fase 0: condiciones de uso de cada fuente

Revisado el 2026-10-11 y el 2026-10-18 en el portal CONOSCE de datos abiertos del OECE:
https://bi.seace.gob.pe/pentaho/api/repos/:public:portal:datosabiertos.html/content?userid=public&password=key

(`userid=public&password=key` es parte del enlace público del portal, no es una credencial personal.)

Lo que sigue es un resumen con mis palabras de lo que dice el portal, no una copia textual. La evidencia original son las capturas del 2026-10-18 en `docs/fase0/evidencia_portal/` (ver al final).

## Lo que dice el portal en general

- **Licencia:** el portal CONOSCE no declara una licencia de datos abiertos (ni CC BY ni otra). Al pie de cada página aparece un aviso de derechos reservados del 2026. Tampoco hay términos de uso escritos.
- **Otro portal del OECE:** el portal de contrataciones abiertas en formato OCDS (contratacionesabiertas.oece.gob.pe) aparece en la ficha de Open Contracting con licencia CC BY 4.0. No lo verifiqué en ese portal y además son otros archivos.
- **Actualización:** la portada indica que los datos están actualizados al 30 de setiembre de 2026. Así aparecía el 11 y el 18 de octubre (captura `Portal_Conosce.png`). Además, el snapshot del 2 de octubre trae ofertas hasta el 23 de setiembre, así que lo más probable es que los dos snapshots de bronze sean del mismo corte. Del 2 de octubre no hay captura que lo confirme. La nota "¡Importante!" dice que se actualizan cada mes, en los primeros cinco días. Los listados de sanciones se actualizan cada semana, según su PDF de características.
- **Nota "¡Importante!"** (es una imagen dentro del portal; capturas `Importante_Conosce_Parte1.png` y `Parte2.png`). En resumen dice cuatro cosas:
  1. La información se centra en procedimientos adjudicados. No se muestran procesos en marcha, con adjudicación incompleta ni cancelados. Aparte se publican el PAC y los datos de las entidades.
  2. Incluye todos los regímenes de contratación registrados en el SEACE, no solo la Ley de Contrataciones. Algunos campos pueden no aplicar a ciertos regímenes.
  3. Cada listado acumula información por año. El año es el de la convocatoria, aunque la buena pro se haya dado en otro año (pone como ejemplo una convocatoria de 2020 adjudicada en 2022, que queda en el archivo 2020).
  4. La información del SEACE es dinámica: los montos adjudicados pueden subir o bajar, y un proveedor o consorcio puede desaparecer de un listado si pierde la adjudicación.
- **Contacto para consultas:** sugerencias_conosce@oece.gob.pe (sirve para preguntar por la licencia).

Los puntos 3 y 4 importan para la tesis: un archivo de un año pasado puede cambiar en descargas futuras. Por eso cada descarga se guarda como un snapshot aparte y no se reemplaza (ADR-001, H-04).

## Por fuente

| Fuente | En bronze | Formato | Qué dice el portal (resumen) |
|---|---|---|---|
| PAC | sí | Excel por año 2018–2026 | Lo que cada entidad programó en su plan anual |
| Convocatoria | sí | Excel por año, más versiones solo SIE y solo contratación directa | Datos de la convocatoria, solo de procedimientos adjudicados, porque un proceso puede anularse, retrotraerse o postergarse |
| Adjudicación | sí | Excel por año, más versión solo SIE | Resultado del proceso (proveedor, valor y cantidad adjudicados), sin procesos con adjudicación incompleta |
| Ofertantes | sí | Excel por año | Personas naturales y jurídicas que presentaron ofertas desde 2018, en procesos adjudicados |
| Proveedores (individual) | sí | Excel por año | Proveedores que ganaron ítems |
| Integrantes de consorcios | sí (2026-10-18) | Excel por año | Listado aparte con los integrantes de los consorcios que ganaron |
| Entidades | sí | Un CSV (estado actual), Windows-1252 | Entidades contratantes del SEACE; la lista cambia por creación o fusión de entidades |
| Procesos desiertos | sí (2026-10-18) | Excel por año | Listado de procesos declarados desiertos |
| Procesos con nulidad | sí (2026-10-18) | Excel por año | Listado de procesos declarados nulos |
| Sanciones | sí (2026-10-18) | 3 CSV, Windows-1252, más el PDF de características | El PDF dice que son sanciones vigentes, pero los archivos traen una ventana de 4 años (ver `dudas_temporales.md`). Las penalidades de contratos no se descargaron |
| RNP conformación jurídica | no, por decisión | Un CSV (estado actual) | Socios, representantes y administradores de proveedores con RNP vigente. Solo datos personales, sin uso en la tesis |
| REMYPE | sí | 2 PDF de 2018 | No viene del portal CONOSCE sino del MTPE. No se registró la URL de descarga ni encontré una licencia. No hay descarga masiva actual; la consulta es por RUC |

Las URLs exactas de cada archivo están en `data/manifests/bronze_manifest.csv`. Todas siguen el patrón `https://conosce.osce.gob.pe/buscador/assets/67ae6c4a/reportes/<modulo>/<año>/<archivo>`. El tramo `67ae6c4a` parece un identificador de versión del sitio y podría cambiar, así que la URL no es un contrato estable.

## Qué hago con esto en la tesis

- Citar al OECE (CONOSCE) y al MTPE como fuentes, con la fecha de descarga de cada snapshot.
- No publicar los archivos originales en un repositorio público mientras no haya una licencia clara. En la Fase 1, `data/` irá en el `.gitignore` y solo se versionarán el código y los manifests.
- Escribir al correo del portal para preguntar la licencia y guardar la respuesta en `docs/fase0/evidencia_portal/`.

## Clasificación preliminar de los datos (H-09)

Es una primera clasificación técnica, no una opinión legal.

- **Datos de personas naturales:**
  - Los RUC que empiezan con 10 son personas naturales con negocio, y los dígitos 3 al 10 son su DNI. Son el 17 % de las ofertas con RUC, el 39 % de los proveedores ganadores y el 38 % de los RUC del REMYPE.
  - Los nombres en `POSTOR`, `PROVEEDOR`, `MIEMBRO` (integrantes de consorcios) y en el REMYPE son, en esos casos, nombres de personas.
  - Los CSV de sanciones traen nombre y RUC de personas naturales sancionadas (un tercio de las filas de inhabilitación). Es información sensible para la reputación del proveedor: se usa solo como regla de elegibilidad y nunca se muestra en resultados.
  - La conformación jurídica del RNP tiene nombres de socios y representantes. Por eso no se descargó.
- **Datos de empresas y del Estado:** RUC 20 (personas jurídicas), entidades públicas, montos, ítems y fechas de los procesos. Son públicos y no son datos personales.
- **Datos derivados:** el perfil por proveedor (historial, rubros, tasa de éxito, marca MYPE) es nuevo y, para personas naturales, puede considerarse dato personal derivado. Se usa solo para la evaluación offline, no se publica por RUC y no se muestran nombres en los resultados.
- **Minimización:** en plata se conserva el RUC como llave y se agrega un `actor_id` interno (ADR-002). Los nombres solo se usan para revisar casos a mano.

## Evidencia guardada

En `docs/fase0/evidencia_portal/` (capturas del 2026-10-18):

- `Portal_Conosce.png`: portada, con "Actualizado al 30 de setiembre del 2026".
- `Importante_Conosce_Parte1.png` y `Importante_Conosce_Parte2.png`: la nota "¡Importante!" completa.

En bronze, junto a los datos:

- `README.txt` de PAC, convocatorias, adjudicaciones, ofertantes, proveedores y entidades: el texto que cada página de módulo muestra sobre su contenido, copiado al descargar.
- `caracteristicassanciones.pdf`: el documento del portal que describe los listados de sanciones.

Opcional, si se quiere completar: una captura del pie de la portada, que es donde aparece el aviso de derechos reservados.
