# ADR-002: Proveedor/RUC como actor y MYPE como atributo temporal

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

## Contexto

El diagrama original hablaba de "MYPE × procedimiento", que no define bien quién recibe la recomendación (H-02). Además, la marca MYPE se cruzaba por RUC contra una lista sin fechas (H-01).

Lo verificado en la Fase 0:

- El REMYPE disponible son dos PDF de 2018 con acreditaciones de 2008 a 2017. Solo trae fecha de acreditación y condición, sin fecha de baja ni historial de cambios. Solo 5 de 314 321 RUC tienen dos condiciones.
- Ningún RUC creado desde 2018 (RUC `20603...` en adelante) aparece en el REMYPE. Solo el 24 % de los proveedores que postulan figura en él.
- El RUC es una buena llave: solo el 0.01 % tiene más de un nombre. Pero en el 4 % de las adjudicaciones con RUC de 11 dígitos, el RUC no pasa el dígito verificador.
- No existe un campo de condición MYPE en los datos de CONOSCE.

## Decisión

- **Actor = proveedor.** Se identifica con un RUC de 11 dígitos, que puede ser de persona natural o jurídica.
- En plata se crea un `actor_id` interno, estable y distinto del RUC, y se guarda el RUC como llave natural. Los RUC con dígito verificador inválido se marcan (`ruc_valido = false`), no se borran.
- **MYPE es un atributo del actor que cambia en el tiempo.** Se guarda en una dimensión con `ruc`, `condicion`, `valid_from`, `valid_to`, `observed_at`, `fuente` y `source_hash`:
  - `valid_from` es la fecha de acreditación.
  - `valid_to` queda vacío, porque el REMYPE no informa bajas.
  - `observed_at` es la fecha del snapshot.
- La marca se resuelve con un join as-of contra el `decision_time`: solo cuenta como MYPE si la acreditación es anterior a `t`.
- Los estados posibles son "MYPE acreditada" y "sin información". Que un RUC no esté en el REMYPE no lo convierte en "no MYPE".
- Regla de exclusión de respaldo: si las adjudicaciones del proveedor en el año anterior a `t` suman más de 1 700 UIT, no puede ser micro ni pequeña empresa. Solo excluye, no confirma.

## Consecuencias

- Las métricas del segmento MYPE solo son confiables para empresas acreditadas hasta 2017. Para las demás se reporta "sin información". Es una limitación declarada.
- Si se consigue una fuente MYPE más nueva (MTPE, SUNAT), entra como otro snapshot de la misma dimensión, sin cambiar el modelo de datos.
- Las recomendaciones y métricas se calculan por actor, no por "MYPE".
