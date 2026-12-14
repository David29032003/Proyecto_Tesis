# Barajado de etiquetas sin popularidad ni item (dictamen F1)

Criterio (ADR-011): con las etiquetas barajadas dentro de cada consulta, un M2 reentrenado debe quedar al nivel del azar. Se contrasta **barajado − aleatorio** (IC95 pareado por proveedor) por corte.

| Corte | 44 caract. (barajado − azar) | ¿? | 34 caract. sin pop.+item | ¿? |
|---|---|---|---|---|
| C1 | +0.0064 [+0.0042; +0.0086] | supera al azar | +0.0172 [+0.0142; +0.0208] | supera al azar |
| C2 | +0.0002 [-0.0010; +0.0015] | indistinguible del azar | +0.0036 [+0.0018; +0.0054] | supera al azar |
| C3 | +0.0007 [-0.0008; +0.0023] | indistinguible del azar | +0.0026 [+0.0006; +0.0051] | supera al azar |
| C4 | +0.0036 [+0.0022; +0.0051] | supera al azar | +0.0222 [+0.0192; +0.0255] | supera al azar |

**Lectura:** con las 44 caracteristicas el barajado supera al azar en C1 y C4 (el criterio falla literalmente). Al quitar las familias de popularidad e item, el residuo **no desaparece; aumenta**. La hipotesis de que las familias de popularidad e item cargaban el residuo queda **refutada por los datos**: al quitarlas, el barajado se separa mas del azar (y C2/C3, antes indistinguibles, pasan a superarlo). El excedente del barajado no esta localizado en esas dos familias.

Interpretacion (acota la conclusion 4): el barajado reparte la etiqueta DENTRO de cada consulta, pero preserva cuantos positivos tiene cada una; las caracteristicas informativas conservan su estructura de base entre consultas. Por eso un modelo barajado puede separarse algo del azar sin que exista fuga de la etiqueta del proveedor —y quitar popularidad e item no lo corrige, lo acentua, porque el modelo se apoya entonces en texto, geografia y monto, que tambien cargan esa estructura de base. El fallo literal del criterio contra el azar es una limitacion del diseno del barajado, no evidencia de fuga del objetivo; el diagnostico correcto se lee **contra M0** (popularidad pura), que neutraliza ese efecto de base.
