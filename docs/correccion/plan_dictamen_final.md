# Plan de corrección — Dictamen final (13 dic 2026)

Estado del dictamen: **conformidad condicionada**. Puntaje documental actual 12,0/19 (+1 por sustentación).
Para la versión de excelencia faltan cuatro cosas, en orden: (1) medir la fuga temporal que queda en *silver*,
(2) alinear título/objetivos/hipótesis/conclusiones con lo que se demuestra (sobre todo H2), (3) entregar un
paquete reproducible que permita rehacer el Cuadro 7 desde predicciones, (4) una edición integral del manuscrito.

Prioridades: **P0** condiciona la validez de una conclusión central · **P1** afecta alcance/coherencia ·
**P2** eleva a excelencia · **P3** edición. Marca cada casilla `[x]` al cerrar.

Trabajo donde yo (Claude) puedo ayudar directamente: 🛠️ código / datos / cuadros.
Trabajo que haces tú en Overleaf: ✍️ redacción.

> **Integrado al manuscrito** (`docs/correccion/informe_tesis_integrado.tex`, 13 dic 2026): además de F4, G3, G4, G5,
> F5 y F2, se incorporaron los puntos 🟡 con su cuadro y texto humanizado: A1 (reformulación de absolutos +
> `tab:incidencia_items` + sensibilidad), A2 (disponibilidad de terceros en §3.6), A3 (denominador plaza actor×lunes),
> B1 (excedente M2−1.15·M1 en el Cuadro 7) + B2 (IC reproducibles), B3 (`tab:segmentos`), C2 (MYPE as-of), C3 (proxy
> por monto + región desconocida), D2 (`tab:frio_procedencia`), D3 (`tab:miradas_c5` + se quitó el absoluto),
> D4 (estabilidad del padrón), E4 (`tab:interacciones`, modelo aditivo) + conclusión 3, F1 (diagnóstico que refuta la
> popularidad) + conclusión 4, F3 (`tab:errores` con 12 casos + `tab:histograma_delta`).
>
> **Segunda tanda integrada (13 dic 2026, "roja"):** D1 (H2 reescrita y contrastable, desenlace en dos niveles,
> Cuadro 9 → "reevaluación exploratoria", objetivo 6, abstract y conclusión 6), E1 (MMR: se quitó el "por
> construcción no puede mejorar" en §2.10, §3.9.7 y la nota del $+$0.2\,\% sin IC), E2 (diversidad@k = grupos
> distintos/$k$, como el código), E3 (fórmula pareada de RankNet/LambdaRank), E5 (nueva subsección "Formulación formal
> del problema": q, candidatos, etiqueta, Top-K, desempate, bordes, invariantes, ejemplo a mano y costos),
> E6 (IDF probabilística real de BM25, config de E5 con prefijo `query:`/128 tokens/mean pooling, M3 con búsqueda
> exacta, se corrigió "sin cómputo"), C1 (población declarada en resumen/objetivo/alcance/conclusión 3) y ref.\ [36]
> al enlace etiquetado. **Pendiente del usuario:** cambio de título C1 (consultar asesor/trámite); H1 (empujar tag
> `bachiller-final`, release/Zenodo con DOI, versionar el `.tex` en el repo, manifiesto único); H2 (reescribir
> `respuesta_observaciones.md` fila por ficha); y el Bloque I (edición integral: Tabla→Cuadro, coma decimal,
> coloquialismos, anglicismos, hyperref, siglas).

---

## FASE 1 — Infraestructura de verificación (hazla primero: toda corrida posterior debe quedar trazada)

- [x] **G1 (P1) 🛠️** — `matriz` (`ml/evaluacion.py`) ahora exige `qi == repeat(range(nq), nc)` y
  `ci == tile(range(nc), nq)` y da error explícito en rejilla vacía. Pruebas nuevas en verde:
  bloques permutados, consulta ausente/repetida y rejilla vacía (`tests/unit/test_metricas.py`).
  La afirmación del PDF (pp. 44, 63) ya es cierta; no requiere suavizarse.
- [x] **G2 (P1) 🛠️** — `comparar` (`ml/evaluacion.py`) exige claves únicas en ambos lados y usa
  `merge(how="outer", validate="one_to_one", indicator=True)`, fallando ante clave ausente o duplicada.
  Pruebas nuevas en verde. Suite completa: 97 passed, 1 deselected.
- [ ] **H1 (P0) 🛠️✍️** — Paquete de reproducción. **Hecho:** (a) `make reproducir-cuadro7`
  (`ml/reproducir_cuadro7.py`) reconstruye el Cuadro 7 desde el CSV por consulta e incluye el contraste del umbral
  de H1 (B1); la salida (`docs/correccion/cuadro7_reconstruido.md`) **coincide exactamente** con la §1.1 del
  dictamen. (b) `make manifiesto` (`pipelines/manifiesto.py`) emite `docs/correccion/manifest.json` con commit,
  entorno, semillas, 95 fuentes bronze y **SHA-256 completo (64) de 1 422 artefactos** (silver/gold/características/
  modelos/predicciones) — reemplaza las huellas de 16 caracteres. **Falta (tú):** correr la corrida final desde un
  commit limpio y **etiquetado**
  (`tag bachiller-final`), dejar `manifest.json` único (ver §4 del dictamen: commit de 40 chars, entorno, semillas,
  SHA-256 **completos** de cada bronze/silver/gold/modelo/predicción, config por modelo, comandos en orden).
  **Versionar la fuente LaTeX** del PDF (hoy está fuera del repo). Publicar en depósito con DOI (Zenodo o release de
  GitHub). Añadir `make reproducir-cuadro7`.
  *Cierre:* tag + commit, manifiesto, DOI/release, log del comando en entorno limpio.
- [ ] **H2 (P1) ✍️** — Rehacer la respuesta a observaciones con el formato de §6 (una fila por ficha A1–H2;
  columnas: ID, hallazgo, decisión, ubicación, evidencia verificable, declarado/comprobado, estado). Marcar
  "Cerrada" solo si un tercero puede ejecutar o leer la evidencia. Reemplaza `docs/correccion/respuesta_observaciones.md`.

---

## FASE 2 — Medición temporal (la única amenaza abierta que puede mover el resultado principal)

- [ ] **A1 (P0) 🛠️✍️** — Revisiones posteriores de un ítem proyectadas al pasado (`dbt/models/silver/items.sql`).
  - [x] **Paso 1 — política de disponibilidad por atributo:** `docs/correccion/disponibilidad_items.md` (descripción,
    CUBSO, monto, cierre, estado, entidad con ocurrencia/vigencia/captura/disponibilidad y riesgo residual).
  - [x] **Paso 2 — incidencia:** `make incidencia-items` (`pipelines/incidencia_items.py`) →
    `docs/correccion/incidencia_items.md`. 175/706 215 ítems multi-versión (0,025 %); candidatos afectados por corte:
    C1 0, C2 0, C3 2, C4 16, V 1, C5 79 (0,99 %).
  - [x] **Paso 4 — regresión con dos capturas:** `tests/temporal/test_items_revision_asof.py` (3 pruebas en verde):
    bajo la política conservadora, añadir una captura posterior no cambia la decisión en `t`.
  - [x] **Paso 3 — sensibilidad:** `make sensibilidad-items` (`ml/sensibilidad_items.py`) →
    `docs/correccion/sensibilidad_items.md`. Reevalúa M1 y M2 con la política conservadora (sin reentrenar). ΔNDCG@10
    pareado con IC por proveedor: milésimas o menos, IC incluye 0 en todos los cortes (C1/C2 exactamente 0).
    El resultado principal es insensible a excluir los ítems dudosos.
  - [ ] **Paso 5 — reformular (✍️, Overleaf):** cambiar las afirmaciones absolutas (pp. 5, 6, 31, 33, 50, 53) a
    "las características respetan las fechas de disponibilidad reconstruidas" y declarar la reconstrucción como
    limitación.
- [x] **A2 (P1) 🛠️✍️** — Disponibilidad de ofertas de terceros. **Hecho:** `docs/correccion/disponibilidad_terceros.md`
  con (a) base normativa citada: la participación/precios se hacen públicos en el **acto de apertura** (≈ cierre), el
  registro de participantes es confidencial y la buena pro se publica después; (b) tabla por característica con la
  fecha de disponibilidad usada y su justificación (las señales de terceros con `cierre+1` coinciden con la apertura;
  las de *gano* usan la buena pro); (c) documentación del límite inclusivo en `c`; (d) sensibilidad: intervalo
  cierre→buena pro de **6 días** de mediana (`make intervalo-publicacion`) y cota por ablación (eliminar las familias
  de terceros cuesta ≤0,010 NDCG@10; retrasarlas 6 días, mucho menos). **Falta (✍️ Overleaf):** incorporar la tabla a
  la §3.6 y la convención inclusiva. *(Opcional: reevaluación directa retrasando las 5 columnas a la buena pro.)*
- [x] **A3 (P1) 🛠️** — Medición de la fuga por selección (`docs/correccion/medicion_fuga_muestreo.md`). **Hecho:**
  script `pipelines/medicion_fuga.py` (`make medicion-fuga`), validado actor por actor contra `consultas.parquet`;
  archivo de diferencias por corte `docs/correccion/fuga_diff_actores.csv` (876 filas, claves HMAC-SHA-256 con clave
  secreta local no publicada). **Denominador corregido**: plazas actor×lunes (19 800/corte), no proveedores, con %
  en un sentido y simétrico (reproducible: V 0,96 %, C1 1,26 %, … C5 0,29 % simétrico). Huellas SHA-256 de los 65
  Parquet de evaluación en `docs/correccion/huellas_evaluacion.csv`; invariancia antes/después argumentada por código
  (el muestreo as-of solo aplica a entrenamiento). ✍️ queda redactar el §3.x del informe con estos números.

---

## FASE 3 — Contrastes (hipótesis, permutación, interacciones)

- [x] **B1 (P0) 🛠️** — Contrastar el **umbral** de H1, no solo la diferencia. **Hecho:** `cuadro7_reconstruido.md`
  (`make reproducir-cuadro7`) ya trae el IC por corte de **M2 − 1,15·M1** (95 % y Bonferroni 98,75 %), con límite
  inferior positivo en los 4 cortes (C1 0,0072 … C4 0,0283). El script ahora imprime **veredictos separados**:
  *contraste del umbral de H1* (se cumple, de signo no de margen → quitar "se cumple holgadamente" en el ✍️) y
  *adopción de M2* (regla aparte: diferencia positiva + ningún segmento cae >5 %, esto último en B3).
- [x] **B3 (P1) 🛠️** — Segunda condición de adopción (ningún segmento cae >5 %). **Hecho:** `ml/segmentos_adopcion.py`
  (`make adopcion-segmentos`) → `docs/correccion/adopcion_segmentos.md` (cuadro de segmentos as-of actividad/región/
  MYPE con IC95 relativo pareado por proveedor) y `metricas_por_consulta_segmentos.csv` (26 000 consultas, sin
  identificadores directos, clave HMAC). **Ningún segmento cae >5 %** (el peor IC relativo queda muy sobre −5 %):
  la 2a condición se cumple.
- [x] **E4 (P1) 🛠️** — Atribución causal a las interacciones. **Hecho:** `ml/interacciones_e4.py`
  (`make interacciones-e4`) entrena el LambdaRank aditivo (`num_leaves=2`, mismas 44 características) →
  `docs/correccion/interacciones_e4.md`. El aditivo logra 0,4662 global (M1 0,4147, M2 0,4973): las **interacciones
  aportan +0,0311** NDCG@10 (≈38 % de la ventaja de M2 sobre M1), IC pareado positivo en los 4 cortes. Acota la
  conclusión 3 (la mayor parte del desempeño viene de las características, no de sus interacciones). ✍️ reescribir conc. 3.
- [x] **F1 (P1) 🛠️** — Barajado de etiquetas. **Hecho:** `ml/barajado_sin_popularidad_f1.py` (`make barajado-f1`) →
  `docs/correccion/barajado_sin_popularidad.md`. El criterio falla literalmente en **C1 y C4** (no C3/C4). **Hallazgo
  inesperado y reportado con honestidad:** reentrenar el barajado **sin** popularidad+ítem (34 caract.) **no elimina
  el residuo, lo aumenta** (C1 +0,0064→+0,0172; C4 +0,0036→+0,0222; C2/C3 pasan a superar el azar) → la hipótesis de
  que esas familias cargaban el residuo queda **refutada**. Interpretación: es una limitación del diseño del barajado
  (estructura de base entre consultas), no fuga del objetivo; el diagnóstico correcto es **contra M0**. ✍️ acotar conc. 4.
- [x] **F3 (P1) 🛠️** — Análisis de errores reproducible. **Hecho:** `ml/analisis_errores_f3.py`
  (`make analisis-errores-f3`) → `docs/correccion/analisis_errores_f3.md` (**Cuadro 15**, 12 casos: 4 de mayor |Δ|
  por grupo mejora/empate/empeora, desempate por id protegido; corte, lunes, id protegido, historial, nº candidatos,
  posición de la oferta observada bajo M1 y M2, 5 características de mayor contribución SHAP de M2) + histograma de Δ
  por consulta + `casos_trazables_f3.csv` (top-10 de M1 y M2 por caso, actor e ítem seudonimizados por HMAC).

---

## FASE 4 — Alcance y arranque en frío (reescribir H2 y alinear título/objetivos/conclusiones)

- [ ] **C1 (P1) ✍️** — Título/objetivos/conclusiones más amplios que la población evaluada (solo 30,0 % de consultas
  son MYPE acreditadas; 64,3 % desconocidas). *Opción preferida:* delimitar la población en el título (ver texto
  sugerido del dictamen) — **consultar con el asesor si cambiar el título requiere trámite**. Si se mantiene,
  declarar la población evaluada idéntica en resumen, abstract, objetivo general, §1.6 y conclusiones. pp. 1,5,6,16,18,45,53.
- [x] **C2 (P1) 🛠️** — Condición MYPE *as-of* sin columna verificable. **Hecho:** la condición as-of ya está por
  consulta en `metricas_por_consulta_segmentos.csv` (7 792 / 16 728 / 1 480, coincide con el dictamen).
  `docs/correccion/mype_asof_c2.md` explica la reconstrucción (`mype_asof` usa `valid_from`=fecha de efecto, no
  `observed_at`=captura) y los retiros de acreditación (fuente 2018 sin `valid_to`: solo puede sobreestimar, acotado
  por el proxy de monto). ✍️ pegar en §3.6.
- [x] **C3 (P2) 🛠️** — "No MYPE por ventas" es un proxy por monto adjudicado. **Hecho:** `pipelines/proxy_monto.py`
  (`make proxy-monto`) → `docs/correccion/proxy_monto_c3.md`. El proxy sobrescribe acreditaciones REMYPE reales en
  **1 382 de 4 634** perfiles; y de los **41 757** perfiles de región `resto`, **18** tienen departamento desconocido
  (deben ser `region_desconocida`). ✍️ renombrar la etiqueta y separar la categoría en el texto (p. 46).
- [ ] **C4 (P2) ✍️** — Cifras externas sin fuente puntual ("fracción significativa del presupuesto", "millón de
  oportunidades/año", participación MYPE). Citar fuente/año/tabla/denominador o retirarlas. Alinear
  `docs/correccion/poblacion_y_etiqueta.md` con el PDF (el Markdown invierte las direcciones del sesgo de recall).
- [ ] **D1 (P0) ✍️** — H2 ilegible y sin desenlace. Restituir H2 contrastable (texto sugerido §5). Desenlace en dos
  niveles: *confirmatorio* con región verificable (REMYPE): +0,0069 [−0,0045; +0,0187] → **no confirmada**;
  *exploratorio* con padrón SUNAT: +0,0837 [+0,0560; +0,1146], condicionado al supuesto de domicilio estable.
  Retitular Cuadro 9 como "reevaluación exploratoria"; ajustar objetivo 6, abstract, conclusión 6 y recomendaciones.
  pp. 5,6,18,19,38–40,46,53.
- [x] **D2 (P1) 🛠️ (parcial)** — Comparaciones de C5 sin archivo pareado. **Hecho:** `ml/frio_pareado_d2.py`
  (`make frio-pareado-d2`) → `docs/correccion/frio_pareado_c5.csv` + `frio_pareado_d2.md`. 311 consultas frías con
  **procedencia de la región** (REMYPE 22 / onboarding 0 / solo SUNAT 193 / sin región 96) y M4−M2 pareado con IC por
  procedencia. Valida el dictamen: "todas" = **+0,0837 [+0,0560; +0,1146]** (= exploratorio exacto) y el subconjunto
  REMYPE verificable son **22 consultas** con IC que toca 0 (no concluyente). **Falta** (requiere re-correr `make
  frio`): columnas M4-sin-región, coincidencia simple y popularidad regional por consulta.
- [ ] **D3 (P1) ✍️** — Selección adaptativa sobre C5 (3 miradas + columna `f_pop_depto_item` retirada). Enumerarlas en
  §4.10 con commit/fecha/config/métrica/decisión; distinguir reglas congeladas de cambios posteriores. Quitar la
  frase "en ningún caso se cambiaron las reglas". pp. 40,51, Anexo C.
- [x] **D4 (P2) 🛠️** — Acotar el supuesto del padrón. **Hecho:** se descargó una captura nueva (2026-12-13, 396 MB)
  y `pipelines/padron_estabilidad.py` (`make padron-estabilidad`) → `docs/correccion/padron_estabilidad_d4.md`. En
  **31 días** cambió de departamento solo el **0,038 %** de los RUC (1 030 de 2 730 778): cota mensual del supuesto de
  domicilio estable → el error es pequeño y acotado, refuerza que H2 por padrón sea exploratoria pero de magnitud
  chica. La captura nueva se guardó en `data/padron_d4/` (fuera de `bronze/sunat`) para no alterar el snapshot único
  del que depende la corrida corregida. ✍️ citar en §3.9.4 / limitación 4.

---

## FASE 5 — Fundamentos / correspondencia con el código

**Bloques LaTeX listos en `docs/correccion/fase5_bloques_latex.md` (anclados en el código). Pegado = ✍️.**

- [x] **E1 (P1) ✍️-listo** — MMR: quitar "por construcción". Bloque con Cuadro 13 (0,4983 λ=0,9 > 0,4973) y el
  matiz de que +0,2 % no se distingue de cero sin IC.
- [x] **E2 (P1) ✍️-listo** — diversidad@k = (nº grupos de rubro distintos en top-k)/k, igual que `ml/evaluacion.py`;
  distinguida del coseno interno de MMR.
- [x] **E3 (P1) ✍️-listo** — Gradiente pareado de LambdaRank + parámetros reales de `ml/modelos.py` (truncation 20,
  lr 0,05, num_leaves 63, seed 0).
- [x] **E5 (P2) ✍️-listo** — Subsección "Formulación del problema" (consulta, `C_q`, historial, etiqueta, puntaje,
  Top-K, desempate, casos vacíos), invariantes y ejemplo a mano (1,5/1,63093 ≈ 0,9197). Pendiente: cuadro de costos
  con cifras reales (lo armo de los `registro.json`/`meta.json` si lo pides).
- [x] **E6 (P2) ✍️-listo** — BM25 (k1=1,5, b=0,75, IDF probabilística, avgdl as-of) + e5-small @ commit 614241f6
  (prefijo `query: ` en **ambos** lados — simétrico, no query:/passage:), M3 = producto punto **exacto**, corregido
  "sin cómputo". Coherente con `ml/texto.py`, `ml/embeddings.py`.

---

## FASE 6 — Estado del arte (búsqueda documentada + matriz)

- [x] **F4 (P1) 🛠️ (parte verificable)** — **Hecho:** `docs/correccion/estado_del_arte_f4.md` con las 4 referencias
  requeridas en BibTeX con **DOI verificado en Crossref** (Ji et al. 2023 `10.1145/3569930` — justo sobre fuga de
  datos offline; Steck 2010 `10.1145/1835804.1835895`; Schnabel et al. 2016 PMLR v48 / arXiv:1602.05352; Wang et al.
  2024 arXiv:2402.05672), el **permalink** correcto (`/tree/bachiller-final`, con la nota de que hay que pushear el
  tag). **Los tres títulos abreviados quedaron completados y verificados en Crossref:** Campos et al. 2014
  (`10.1007/s11257-012-9136-x`), García Rodríguez et al. 2020 (`10.1155/2020/8858258`, ref. [11]) y Nai et al. 2023
  (`10.1016/j.clsr.2023.105887`, ref. [12]). **Búsqueda y matriz hechas:** `docs/correccion/busqueda_y_matriz_f4.md`
  con protocolo (bases, cadenas ES/EN, criterios, PRISMA), **conteos reales de OpenAlex** (consulta 2026-12-13; p. ej.
  contratación pública + recomendación = 6, respalda el nicho escaso) con las columnas de Scopus/WoS/IEEE listas para
  correr, y la **matriz de 16 trabajos reales × 5 ejes** (DOIs verificados en Crossref). ✍️ solo falta correr las
  cadenas en las bases con suscripción de la UNI y anotar esos conteos.
- [ ] **F2 (P2) ✍️** — Piloto diario. *Recomendación:* vía **equivalencia** (TOST, margen ±0,02, IC 90 %) si quieres
  sostener "se parece"; si no, vía descriptiva (quitar toda inferencia de igualdad). Declarar que lunes y otras
  fechas evalúan candidatos distintos. §3.11, conclusión 5.
- [x] **F5 (P2) 🛠️** — **Hecho:** `ml/sensibilidad_ic_f5.py` (`make sensibilidad-ic-f5`) →
  `docs/correccion/sensibilidad_ic_f5.md`. IC de M2−M1 y del excedente del umbral bajo bootstrap por **proveedor /
  lunes / proveedor×lunes**: el signo se mantiene positivo en los tres (lunes da el IC más ancho, como se espera) →
  la conclusión de H1 es robusta a la dependencia intra-lunes. ✍️ añadir sesgo de exposición y dependencia
  intra-lunes a §4.8 citando esta tabla.

---

## FASE 7 — Software restante

- [x] **G3 (P2) 🛠️** — **Hecho:** prueba `tests/integracion/test_paridad_servicio.py` (pasa) + caso de evidencia
  `servicio/paridad.py` → `docs/correccion/paridad_servicio_g3.md` (`make paridad-servicio`). Para un proveedor con
  historial en un lunes evaluable, servir y evaluar dan **orden idéntico** y **diferencia de puntaje = 0** (el
  servicio solo redondea a 4 decimales). Actor seudonimizado por HMAC + huella SHA-256 del modelo.
- [x] **G4 (P2) 🛠️✍️** — **Hecho (🛠️):** `pipelines/reseudonimizar_g4.py` (`make reseudonimizar-g4`) regenera
  `metricas_por_consulta_protegidas.csv` con **HMAC-SHA-256 y clave secreta local** en vez del hash sin clave
  reversible; verificado que no cambia el Cuadro 7 (mismas 26 000 filas, 11 499 proveedores, medias idénticas). El
  resto de la evidencia ya usaba HMAC. **Bloque LaTeX de §3.12 (token/BOLA) listo** en
  `docs/correccion/token_seudonimizacion_g4.md`. ✍️ solo pegar ese bloque.
- [x] **G5 (P2) 🛠️✍️** — **Hecho:** log `pytest -rA --junitxml` en `docs/correccion/pytest_g5.{log,xml}` y análisis
  en `docs/correccion/conteo_pruebas_g5.md`. Conteo reproducible vigente: **102 recopiladas, 101 pasan, 1
  deseleccionada** (`lento`, reconstrucción); el número subió respecto del PDF porque las correcciones añadieron
  pruebas de regresión. Clasificación: 42 puras (corren en cualquier clon) + 60 dependientes de datos. ✍️ actualizar
  la conclusión 10 (p. 54) a este conteo.

---

## FASE 8 — Edición integral y cierre (Bloque I + Anexo 1)

Reglas globales (aplican a todo el manuscrito):
- [ ] **I.1 ✍️** — Cuadros: numerar desde 1, usar siempre "Cuadro" (nunca "Tabla"), todas las remisiones con `\ref`
  (el Anexo E remite al Cuadro 16 cuando el análisis de errores está en el 15).
- [ ] **I.2 ✍️** — Notación numérica: una sola convención decimal en texto y cuadros; si coma decimal, también en
  porcentajes e intervalos.
- [ ] **I.3 ✍️** — Registro: quitar coloquialismos ("le gana", "mueve la aguja", "colapsa", "pase libre", "colar",
  "se voltea", "contagiado").
- [ ] **I.4 ✍️** — Anglicismos: cursiva + equivalente al primer uso (offline, on the spot, match, testear, embedding);
  "ad hoc" sin guion.
- [ ] **I.5 ✍️** — Afirmaciones absolutas: revisar "ninguna/siempre/nunca/garantiza/demuestra/resolver" y respaldar o matizar.
- [ ] **I.6 ✍️** — Encabezados/índice: no duplicar numeración arábiga y romana ("1. Capítulo I"); sin títulos partidos
  con guion; una sola entrada de Anexos con subentradas.
- [ ] **I.7 ✍️** — Enlaces: `hyperref` sin marcos rojos (`hidelinks` o `colorlinks` en negro).
- [ ] **I.8 ✍️** — Nombres institucionales: definir OECE (antes OSCE) al primer uso; "Registro de la Micro y Pequeña
  Empresa (REMYPE)".
- [ ] **I.9 ✍️** — Coherencia final: tras recompilar, buscar cada cifra del resumen y de las conclusiones en el cuerpo
  y los cuadros. Caso conocido: M2 frío en C1–C4 es 0,0120 (p. 38 dice 0,0122).
- [ ] **Anexo 1 ✍️** — Resolver o justificar las 130 incidencias por página (23 altas, 53 medias, 54 bajas).

---

## Entregables finales (§7.1) y verificación (§7.2)

- [ ] PDF corregido + fuente LaTeX versionada en el mismo commit.
- [ ] Tag del commit final + manifiesto de corrida.
- [ ] Paquete de reproducción con DOI + `make reproducir-cuadro7`.
- [ ] CSV pareados: C1–C4 con columnas de segmento, y C5 frío con procedencia de la región.
- [ ] Log de pruebas JUnit.
- [ ] Respuesta a observaciones (formato §6).
- [ ] Registro de cambios de cifras (valor anterior → nuevo).

## Sustentación (§8, vale 1 punto)
Preparar 3 demostraciones con datos sintéticos/autorizados: no interferencia temporal, reconstrucción de una fila del
Cuadro 7 y límites de C5. El dictamen trae 14 preguntas probables con la evidencia esperada (§8).
