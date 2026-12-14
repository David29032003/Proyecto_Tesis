# Búsqueda documentada y matriz de trabajos (dictamen F4)

> Honestidad metodológica: los **conteos de OpenAlex son reales y reproducibles** (consulta del 2026-12-13, base
> bibliográfica abierta, sin clave). Las columnas de Scopus/WoS/IEEE/ACM se dejan con la **cadena lista** para que
> las corras con las suscripciones de la UNI y anotes el número que devuelvan ese día: esos conteos deben salir de
> una corrida real, no inventarse. El conjunto **incluido** es la matriz de la §4, que sí está construida y
> verificada.

## 1. Protocolo de búsqueda

- **Fecha de la búsqueda:** 2026-12-13 (OpenAlex ejecutada; repetir en las bases con suscripción el mismo día que se redacte).
- **Bases:** OpenAlex (abierta, ejecutada), Scopus, Web of Science, IEEE Xplore, ACM Digital Library, Google Scholar y SciELO (para la literatura en español).
- **Idiomas:** inglés y español.
- **Ventana:** sin límite inferior para los trabajos fundacionales; énfasis en 2021–2026 para el estado reciente.
- **Criterios de inclusión:** (i) sistemas de recomendación o ranking de aprendizaje; (ii) que traten al menos uno de los cinco ejes; (iii) con evaluación empírica o aporte metodológico claro.
- **Criterios de exclusión:** sin revisión por pares y sin repositorio verificable; recomendación ajena al dominio (p. ej. películas) salvo que aporte método directamente reutilizado; duplicados entre bases.

### Cadenas de búsqueda (ES / EN)

```
EN:  ("public procurement" OR "government contracting" OR "e-procurement") AND ("recommender system" OR "recommendation")
EN:  "recommender system" AND ("data leakage" OR "temporal evaluation" OR "time-aware" OR "offline evaluation")
EN:  "recommender system" AND ("exposure bias" OR "missing not at random" OR "implicit feedback")
EN:  "recommender system" AND ("cold start" OR "cold-start") AND user
EN:  ("news recommendation" OR "job recommendation") AND (temporal OR freshness OR ephemeral)
ES:  ("contratación pública" OR "compras públicas") AND ("sistema de recomendación" OR recomendación)
```

### Conteos (OpenAlex, title+abstract, 2026-12-13)

| Eje | Cadena (frase exacta OpenAlex) | Total | Desde 2021 | Scopus | WoS | IEEE | ACM |
|---|---|---|---|---|---|---|---|
| 1. Contratación pública + recomendación | "public procurement" + "recommender system" | 6 | 6 | _(correr)_ | | | |
| 2a. Fuga de datos en recomendadores | "recommender" + "data leakage" | 233 | 208 | | | | |
| 2b. Evaluación temporal | "recommender" + "temporal evaluation" | 67 | 40 | | | | |
| 3a. Sesgo de exposición | "recommender" + "exposure bias" | 93 | 86 | | | | |
| 3b. No ausente al azar (MNAR) | "recommender" + "missing not at random" | 136 | 81 | | | | |
| 4. Arranque en frío | "recommender" + "cold start" | 5 034 | 2 725 | | | | |
| 5a. Noticias efímeras | "news recommendation" + temporal | 101 | 65 | | | | |
| 5b. Empleo | "job recommendation" | 1 055 | 784 | | | | |
| ES. Contratación pública (español) | "contratación pública" + recomendación | 36 | 13 | | | | |

**Lectura del conteo:** la intersección específica —recomendación **en contratación pública**— es escasa (6 en
inglés, 36 en español), lo que respalda, ahora con evidencia, que el nicho está poco cubierto; en cambio los ejes
metodológicos (arranque en frío, 5 034; empleo, 1 055) son campos maduros de los que este trabajo toma método. Esto
sustituye a la afirmación sin respaldo "hasta donde se revisó, no existe".

### Flujo (PRISMA simplificado)

Identificados (suma de bases, tras la corrida) → menos duplicados → cribados por título/resumen → leídos a texto
completo → **incluidos: los 16 trabajos de la matriz** (§4). Completar los números de cada etapa con la corrida real
en las bases con suscripción; el conjunto incluido ya está fijado abajo.

## 2. Matriz de trabajos (16, cinco ejes)

✓ = el trabajo aborda ese eje. Ejes: **1** contratación pública · **2** evaluación temporal / fuga · **3** implícito
/ exposición / MNAR · **4** arranque en frío · **5** ítems efímeros (noticias/empleo).

| # | Trabajo | 1 | 2 | 3 | 4 | 5 | Relación con este trabajo |
|---|---|:-:|:-:|:-:|:-:|:-:|---|
| 1 | García Rodríguez et al. 2020, *Complexity* (10.1155/2020/8858258) | ✓ | | | | | Recomendador de postores en contratación (España); referencia directa del dominio [11] |
| 2 | Nai et al. 2023, *Computer Law & Security Review* (10.1016/j.clsr.2023.105887) | ✓ | | | | ✓ | Texto sobre documentos de contratación; motivó probar embeddings densos (M5) [12] |
| 3 | Ji et al. 2023, *TOIS* (10.1145/3569930) | | ✓ | | | | Fuga de datos en evaluación offline: justifica el protocolo *as-of* (A1–A3) |
| 4 | Campos et al. 2014, *UMUAI* (10.1007/s11257-012-9136-x) | | ✓ | | | | Protocolos de evaluación temporal: sustenta el corte por lunes |
| 5 | Meng et al. 2020, *RecSys* (10.1145/3383313.3418479) | | ✓ | ✓ | | | Estrategias de partición temporal vs aleatoria para evaluar |
| 6 | Hu, Koren & Volinsky 2008, *ICDM* (10.1109/icdm.2008.22) | | | ✓ | | | Retroalimentación implícita: la oferta como señal positiva débil |
| 7 | Steck 2010, *KDD* (10.1145/1835804.1835895) | | ✓ | ✓ | | | Datos no ausentes al azar (MNAR); métricas tipo hit-rate |
| 8 | Schnabel et al. 2016, *ICML* (PMLR v48; arXiv:1602.05352) | | ✓ | ✓ | | | Recomendación como tratamiento / IPS: sesgo de exposición |
| 9 | Volkovs, Yu & Poutanen 2017, *RecSys Challenge* (10.1145/3124791.3124792) | | | | ✓ | | Arranque en frío basado en contenido: compara con M4 |
| 10 | Wu et al. 2020, *ACL* — MIND (10.18653/v1/2020.acl-main.331) | | ✓ | | | ✓ | Recomendación de noticias: ítems efímeros con rotación rápida |
| 11 | Robertson & Zaragoza 2009, *FnT IR* (10.1561/1500000019) | | | | | | BM25: la señal de texto lado-documento (§2.5, E6) |
| 12 | Reimers & Gurevych 2019, *EMNLP* (10.18653/v1/d19-1410) | | | | ✓ | ✓ | SBERT: embeddings de texto para contenido sin historial |
| 13 | Wang et al. 2024, *arXiv:2402.05672* (MSR-TR-2024-45) | | | | ✓ | | multilingual-e5-small: embeddings de M3; texto para frío |
| 14 | Burges 2010, *MSR-TR-2010-82* | | ✓ | | | | LambdaRank/LambdaMART: el objetivo de M2 (§2.5) |
| 15 | Ke et al. 2017, *NeurIPS* — LightGBM | | | | | | GBDT eficiente: el optimizador de M2 |
| 16 | Kenthapadi et al. 2017, *RecSys* (10.1145/3109859.3109921) | | | | ✓ | ✓ | Recomendación de empleo a escala (LinkedIn): ítems efímeros y arranque en frío |

> Nota: las filas 11–15 son los **fundamentos del método** que el trabajo usa (texto, ranking, GBDT, embeddings);
> se incluyen porque el dictamen pide trazar la correspondencia método↔literatura. **Todas las filas con DOI están
> verificadas en Crossref / la fuente oficial**; Burges 2010 (MSR-TR-2010-82) y Ke et al. 2017 (LightGBM, NeurIPS)
> son informe técnico y actas sin DOI, y se citan por su identificador de serie. Los BibTeX de las referencias
> requeridas están en `estado_del_arte_f4.md`.

## 3. Reproducir los conteos de OpenAlex

```
https://api.openalex.org/works?filter=title_and_abstract.search:"public procurement" "recommender system"&per-page=1
```

Cambia la frase por cada cadena de la tabla y lee `meta.count`. Añade `,from_publication_date:2021-01-01` para el
conteo reciente. Es la misma consulta que generó los números de arriba.
