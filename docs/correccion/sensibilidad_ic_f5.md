# Sensibilidad del IC al agrupamiento del bootstrap (dictamen F5)

Las consultas no son del todo independientes: las de un mismo proveedor comparten su historial y las de un mismo lunes comparten los candidatos (sesgo de exposicion). Se recompone el IC95 pareado de **M2 − M1** y del **excedente M2 − 1,15·M1** (umbral de H1) remuestreando tres unidades distintas, sobre C1-C4. B = 1000, semilla 0.

| Magnitud | Agrupamiento (unidad remuestreada) | Nº unidades | Media | IC95 |
|---|---|---|---|---|
| M2 − M1 | proveedor | 11,499 | +0.0826 | [+0.0788; +0.0868] |
| M2 − M1 | lunes | 52 | +0.0826 | [+0.0787; +0.0870] |
| M2 − M1 | proveedor x lunes | 26,000 | +0.0826 | [+0.0795; +0.0857] |
| excedente M2 − 1,15·M1 | proveedor | 11,499 | +0.0204 | [+0.0161; +0.0249] |
| excedente M2 − 1,15·M1 | lunes | 52 | +0.0204 | [+0.0164; +0.0245] |
| excedente M2 − 1,15·M1 | proveedor x lunes | 26,000 | +0.0204 | [+0.0170; +0.0237] |

**Lectura:** el límite inferior de **M2 − M1** es positivo con los tres agrupamientos (sí), y el del **excedente del umbral** también (sí). El signo del contraste de H1 **no depende** de tratar como unidad al proveedor, al lunes o a la celda proveedor×lunes: es robusto al supuesto de independencia entre consultas. Como se esperaba, agrupar por lunes (menos unidades, más correlación interna) da el IC más ancho, pero sin cambiar el signo.
