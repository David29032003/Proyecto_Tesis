# Proxy por monto adjudicado y "region desconocida" (dictamen C3)

## 1. "No MYPE por ventas" es un proxy por monto, no la condicion MYPE

En `pipelines/oro.py` la etiqueta se asigna asi (as-of el lunes):

```
mype_estado = 'no_mype_por_ventas'  si adjudicado_365 > tope_MYPE
            = 'acreditada'          si hay condicion REMYPE vigente
            = 'sin_informacion'     en otro caso
```

El primer caso **sobrescribe** al segundo: un proveedor con acreditacion REMYPE vigente pero con monto adjudicado
por encima del tope queda marcado `no_mype_por_ventas`. Por eso la etiqueta debe leerse como
**"excluido por monto adjudicado (proxy)"**, no como "no es MYPE".

Cruce con la acreditacion REMYPE (perfiles actor x lunes):

| | Perfiles | Actores distintos |
|---|---|---|
| `no_mype_por_ventas` (proxy por monto) | 4,634 | 579 |
| de esos, con acreditacion REMYPE vigente | 1,382 | — |

Es decir, en **1,382 de 4,634** perfiles (30 %) el proxy excluye por monto a un proveedor que
**si** estaba acreditado como MYPE. El proxy es una cota superior de ventas, util para no tratar como micro a un
proveedor con adjudicaciones grandes, pero no sustituye a la condicion declarada; conviene reportarlo como tal.

## 2. "Region desconocida" debe ser su propia categoria

La region se arma como `lima_callao` / `resto` / `sin_historial`. Un proveedor **con** historial pero con
departamento principal desconocido cae hoy en `resto`, mezclando "otra region del pais" con "region no observada".

| Region | Perfiles |
|---|---|
| `resto` (total) | 41,757 |
| de esos, con departamento desconocido | 18 |

Son **18 de 41,757**: pocos, pero conviene separarlos como **`region_desconocida`** para no atribuir a
"resto del pais" casos sin region observada. El impacto en los resultados es despreciable por el volumen, pero la
categoria queda limpia.
