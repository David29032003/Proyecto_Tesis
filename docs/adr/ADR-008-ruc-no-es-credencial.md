# ADR-008: El RUC no es una credencial

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

La tesis no incluye API ni tablero (confirmado con el asesor el 2026-10-18). Los resultados se entregan como evaluación offline, con métricas agregadas, y no se publica ninguna recomendación ni perfil por RUC. Si más adelante se hace un servicio, "recomendaciones por RUC" significa que el proveedor es el sujeto de la recomendación, no que conocer un RUC dé acceso a ella. Toda consulta tendría que pasar autenticación y una verificación de que el usuario autenticado representa a ese RUC (BOLA, OWASP API Security). Esto pesa más porque el 39 % de los proveedores ganadores son personas naturales (RUC 10, que contiene el DNI). En los notebooks y reportes no se muestran nombres ni RUC de personas naturales, salvo en revisiones internas.
