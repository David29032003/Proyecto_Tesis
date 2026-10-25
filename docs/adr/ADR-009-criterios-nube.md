# ADR-009: Criterios para migrar a la nube

Estado: aceptado (confirmación verbal del asesor, 2026-10-18). Propuesto el 2026-10-11.

Se sigue en local mientras no se cumpla al menos uno de estos criterios medidos:

- La reconstrucción completa de bronze a oro más la evaluación pasa de 2 horas en la laptop. Hoy, cargar todo bronze toma entre 2 y 3 minutos.
- Los datos pasan de 100 GB. Hoy bronze ocupa 1 GB.
- Hace falta ejecución automática 24/7 sin depender de mi computadora.
- Hay varios usuarios o un servicio expuesto a usuarios externos.
- La universidad o una institución exige un entorno específico.

Si se cumple alguno, se comparan al menos tres opciones con costo estimado: seguir local, una VM o contenedor con el mismo stack, y servicios gestionados de AWS. Ninguna de esas condiciones se da en el alcance actual de la tesis.
