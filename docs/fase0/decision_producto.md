# Fase 0: decisión de producto

## Propuesta

Hacer el **Producto B** (oportunidad operacional: ítems ya convocados y abiertos) como núcleo de la tesis. El **Producto A** (alerta temprana con el PAC) queda fuera de lo que se evalúa en la tesis: desde ahora solo se guardan snapshots mensuales del PAC para que pueda evaluarse en un trabajo futuro.

## Por qué

En contra de evaluar el Producto A ahora:

- El PAC solo trae la última versión. No se puede saber qué contenía el plan en una fecha pasada (H-11).
- La fecha de versión que trae cada proceso es la de su última modificación, no la de entrada. En el 6.9 % de los procesos enlazados, la convocatoria ocurrió antes de esa fecha.
- Desde 2020 esa fecha viene redondeada al mes.
- El PAC no trae código CUBSO ni monto. Solo el 19.6 % de sus ítems termina en una convocatoria con el mismo texto (EDA parte 1).
- Cualquier backtesting del PAC antes de octubre de 2026 usaría información futura. Habría que declararlo no evaluable.

A favor del Producto B:

- Cada ítem tiene fecha de convocatoria y, en el 87 % de los casos, fecha de presentación de ofertas. Con eso se puede definir cuándo estuvo abierto, sin depender de un resultado posterior.
- La ventana para postular es corta (11 días en la mediana). Justo ahí es donde una recomendación ayuda.
- Hay señal: el 41 % de los ítems tuvo un solo postor, y el historial predice (entre proveedores con historial, el 60 % de las ofertas repite rubro y el 60 % repite entidad).
- El sesgo de usar solo adjudicados (H-12) se reduce con los módulos de desiertos y nulos, que ya están en bronze. Aportan cerca de 3 de cada 10 ítems abiertos en una semana.

## Definiciones (gate de la Fase 0)

- **Usuario:** el proveedor, identificado por un RUC de 11 dígitos. Puede ser persona natural (RUC 10) o jurídica (RUC 20). El consorcio no es usuario (ADR-005). Ser MYPE es un atributo del proveedor que cambia en el tiempo, no el usuario (ADR-002).
- **Ítem:** un ítem de un procedimiento convocado, con llave `(codigo_convocatoria, n_item)`.
  - Se excluyen contratación directa, convenios y contratación internacional, porque no están abiertos a cualquier postor ni tienen ventana de ofertas.
  - El alcance de la tesis son bienes y servicios: son el 83 % de los ítems y tienen pocos consorcios (3 % de las ofertas en bienes y 17 % en servicios, frente a cerca de la mitad en obras).
- **decision_time:** cada lunes a las 00:00, hora de Lima. `query_id = (ruc, lunes)`.
- **Fuente de candidatos:** los ítems abiertos ese lunes, es decir `fecha_convocatoria <= t < fecha_presentacion_propuesta`.
  - Se toman de convocatorias adjudicadas más desiertos y nulos.
  - En la mediana hay unos 2 600 ítems de bienes y servicios abiertos cada lunes (1 800 si se usaran solo las adjudicadas).
  - Que un ítem esté en el conjunto de candidatos nunca depende de que se haya adjudicado después.
- **Etiqueta:** el proveedor presentó oferta al ítem (listado de ofertantes), dentro de la ventana del ítem. "Ganó" (adjudicaciones) es un nivel más fuerte y se reporta aparte. No postular no significa que el ítem no fuera relevante (positive-unlabeled).
- **Fuente de etiquetas:** ofertantes y adjudicaciones. Va separada de la fuente de candidatos.
- **Periodos:**
  - El PAC no es evaluable antes del primer snapshot (2026-10-02).
  - Para el Producto B, los cortes rodantes se definen en la Fase 2 dentro de 2019–2026.
  - Lo cancelado y lo que seguía en marcha al corte no está en ninguna fuente; se declara como sesgo residual.
  - Las últimas semanas antes de cada snapshot se excluyen (embargo), porque sus ítems todavía no se adjudican ni se declaran desiertos.

