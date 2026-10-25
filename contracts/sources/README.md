# Contratos de fuente

Un archivo por fuente de bronze. La ingesta (`pipelines/ingesta.py`) los lee y falla si un archivo no cumple.

Qué declara cada contrato:

- `formato`: xlsx, csv o pdf. Se revisa el contenido real del archivo, no solo la extensión.
- `archivos`: patrón del nombre de los archivos de datos (los diccionarios y README.txt no se ingieren).
- `huellas`: huellas de esquema aceptadas. La huella es el md5 (12 caracteres) de los nombres de columna en mayúsculas unidos con `|`, igual que en `data/manifests/bronze_manifest.csv`. Si aparece una huella nueva, la ingesta se detiene.
- `renombrar`: nombres que cambian según el año y su nombre común (por ejemplo `COL_10` y `SECTOR / NIVEL DE GOBIERNO` pasan a `SECTOR`).
- `columnas`: las columnas que deben quedar después de renombrar, en ese orden.
- `fechas`: formato permitido de cada columna de fecha. Si un valor no calza con ninguno, la ingesta se detiene y muestra ejemplos.
- `numeros`: columnas que tienen que ser números (montos, cantidades, n.º de ítem).
- `codigos`: identificadores con el patrón que deben cumplir (expresión regular). Por ejemplo, un postor puede ser un RUC de 11 dígitos, un código de consorcio o un código con letra (`L...`, `X...`) de proveedores sin RUC.
- `excepciones`: valores puntuales que no cumplen el patrón, ya revisados a mano. Pasan a staging y en plata quedan marcados como inválidos. Cualquier otro valor raro detiene la ingesta.
- `codificacion` y `separador`: solo para CSV.
- `datos_personales`: columnas que pueden traer nombres o documentos de personas naturales. Se guardan en staging (local, como bronze) pero no pasan a plata.

Formatos de fecha:

| nombre | ejemplo |
|---|---|
| iso | `2026-04-06` o `2026-01-12 13:59:00` (celdas de fecha de Excel quedan así) |
| dmy | `06/01/2026` |
| dmy2 | `17/07/13` |
| compacta | `20260915` |

Si cambia el formato de una fuente, se agrega la huella nueva al contrato con una nota de qué cambió, y se revisa que las columnas sigan significando lo mismo.
