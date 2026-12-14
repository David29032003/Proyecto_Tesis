# Cuadro 7 reconstruido desde las metricas por consulta

Generado por `ml/reproducir_cuadro7.py` desde `docs\correccion\metricas_por_consulta_protegidas.csv` (26000 consultas, 11499 proveedores). Bootstrap pareado por proveedor, B = 1000, semilla 0.

| Corte | M2 | M1 | Mejora rel. | IC95 M2-M1 | IC95 M2-1,15·M1 | IC98,75 % (Bonf.) |
|---|---|---|---|---|---|---|
| C1 | 0.4729 | 0.3979 | 18.85 % | [0.0678; 0.0821] | [0.0073; 0.0231] | [0.0061; 0.0253] |
| C2 | 0.4517 | 0.3796 | 18.98 % | [0.0655; 0.0790] | [0.0080; 0.0227] | [0.0055; 0.0245] |
| C3 | 0.5516 | 0.4667 | 18.19 % | [0.0770; 0.0940] | [0.0059; 0.0252] | [0.0043; 0.0270] |
| C4 | 0.5131 | 0.4147 | 23.74 % | [0.0913; 0.1060] | [0.0286; 0.0445] | [0.0258; 0.0466] |
| Global | 0.4973 | 0.4147 | 19.91 % | [0.0786; 0.0867] | [0.0162; 0.0250] | [0.0144; 0.0258] |

**Veredictos separados (no confundir el contraste de la hipotesis con la decision de adoptar el modelo):**

1. *Contraste del umbral de H1* — H1 afirma una mejora de al menos 15 %. Se contrasta el **excedente** M2 - 1,15*M1, no solo la diferencia. El limite inferior del excedente es positivo en los cuatro cortes (C1 0.0073 ... C4 0.0286) y se mantiene positivo con correccion de Bonferroni por los cuatro cortes: **H1 se cumple**. No decir "se cumple holgadamente": el contraste es de signo, no de margen.

2. *Adopcion de M2* — es una regla distinta con dos condiciones: (a) la diferencia pareada M2 - M1 es positiva en todos los cortes (lo es: C1 0.0678 ... C4 0.0913), se cumple; (b) ningun segmento cae mas de 5 % respecto de M1, condicion que se evalua aparte en el cuadro de segmentos (dictamen B3).
