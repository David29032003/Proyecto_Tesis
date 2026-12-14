# Estado del arte (dictamen F4): referencias verificadas, permalink y andamiaje de la búsqueda

## 1. Referencias clave verificadas (BibTeX listo)

DOIs comprobados en Crossref / la fuente oficial (diciembre 2026). Las de PMLR y arXiv no tienen DOI; se citan por
su serie y su identificador.

```bibtex
@article{ji2023dataleakage,
  author  = {Ji, Yitong and Sun, Aixin and Zhang, Jie and Li, Chenliang},
  title   = {A Critical Study on Data Leakage in Recommender System Offline Evaluation},
  journal = {ACM Transactions on Information Systems},
  volume  = {41},
  number  = {3},
  articleno = {75},
  numpages  = {27},
  year    = {2023},
  doi     = {10.1145/3569930}
}

@inproceedings{steck2010mnar,
  author    = {Steck, Harald},
  title     = {Training and Testing of Recommender Systems on Data Missing Not at Random},
  booktitle = {Proceedings of the 16th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '10)},
  pages     = {713--722},
  year      = {2010},
  publisher = {ACM},
  doi       = {10.1145/1835804.1835895}
}

@inproceedings{schnabel2016treatments,
  author    = {Schnabel, Tobias and Swaminathan, Adith and Singh, Ashudeep and Chandak, Navin and Joachims, Thorsten},
  title     = {Recommendations as Treatments: Debiasing Learning and Evaluation},
  booktitle = {Proceedings of the 33rd International Conference on Machine Learning (ICML)},
  series    = {Proceedings of Machine Learning Research},
  volume    = {48},
  pages     = {1670--1679},
  year      = {2016},
  note      = {PMLR; arXiv:1602.05352}
}

@techreport{wang2024me5,
  author      = {Wang, Liang and Yang, Nan and Huang, Xiaolong and Yang, Linjun and Majumder, Rangan and Wei, Furu},
  title       = {Multilingual E5 Text Embeddings: A Technical Report},
  institution = {Microsoft},
  number      = {MSR-TR-2024-45},
  year        = {2024},
  note        = {arXiv:2402.05672}
}
```

> Nota de pertinencia: Ji et al. (2023) es sobre **fuga de datos en la evaluación offline** de recomendadores —el
> mismo problema que corrige este trabajo (A1–A3)—, así que conviene citarlo al justificar el protocolo *as-of*.
> Steck (2010) y Schnabel et al. (2016) sostienen el tratamiento de "missing not at random" y el sesgo de
> exposición (F5). Wang et al. (2024) es la fuente de `multilingual-e5-small` (M3, E6).

## 2. Títulos abreviados completados (DOI verificado en Crossref)

Los tres que el dictamen pide completar. Títulos completos y DOI comprobados:

```bibtex
@article{campos2014timeaware,
  author  = {Campos, Pedro G. and D{\'i}ez, Fernando and Cantador, Iv{\'a}n},
  title   = {Time-aware recommender systems: a comprehensive survey and analysis of existing evaluation protocols},
  journal = {User Modeling and User-Adapted Interaction},
  volume  = {24},
  number  = {1--2},
  pages   = {67--119},
  year    = {2014},
  doi     = {10.1007/s11257-012-9136-x}
}

@article{garciarodriguez2020bidders,
  author  = {Garc{\'i}a Rodr{\'i}guez, Manuel J. and Rodr{\'i}guez Montequ{\'i}n, Vicente and
             Ortega Fern{\'a}ndez, Francisco and Villanueva Balsera, Joaqu{\'i}n M.},
  title   = {Bidders Recommender for Public Procurement Auctions Using Machine Learning:
             Data Analysis, Algorithm, and Case Study with Tenders from Spain},
  journal = {Complexity},
  volume  = {2020},
  articleno = {8858258},
  year    = {2020},
  doi     = {10.1155/2020/8858258}
}

@article{nai2023publictenders,
  author  = {Nai, Roberto and Meo, Rosa and Morina, Gabriele and Pasteris, Paolo},
  title   = {Public tenders, complaints, machine learning and recommender systems:
             a case study in public administration},
  journal = {Computer Law \& Security Review},
  volume  = {51},
  articleno = {105887},
  year    = {2023},
  doi     = {10.1016/j.clsr.2023.105887}
}
```

- **Campos et al. (2014)** — el título completo incluye "...analysis of existing evaluation protocols", tal como pide
  el dictamen. Es la referencia de evaluación temporal.
- **García Rodríguez et al. (2020)** — recomendador de postores para licitaciones públicas (busca empresas para una
  licitación con *random forest*, datos de España); es tu referencia [11].
- **Nai et al. (2023)** — "a case study in public administration" (coincide con el fragmento del dictamen); usa
  aprendizaje automático y texto sobre documentos de contratación y quejas; es tu referencia [12], la que motivó
  probar embeddings densos (M5).

## 3. Permalink al commit (reemplazar `/tree/main`)

El enlace `https://github.com/David29032003/Proyecto_Tesis/tree/main` apunta a una rama móvil; el dictamen pide un
**permalink inmutable**. Usa el tag de la entrega:

```
https://github.com/David29032003/Proyecto_Tesis/tree/bachiller-final
```

o, para un archivo concreto:

```
https://github.com/David29032003/Proyecto_Tesis/blob/<commit>/ruta/al/archivo
```

**Importante:** el permalink solo resuelve cuando el commit/tag está **pusheado** a GitHub. El commit local actual
(`f5b1301`) aún no está subido; crea y sube el tag `bachiller-final` (punto H1 del plan) y usa ese enlace.

## 4. Andamiaje de la búsqueda (para redactar — ✍️)

Documentar, en una tabla, el protocolo de búsqueda:

| Base | Cadena (ES / EN) | Fecha de consulta | Resultados | Tras criterios |
|---|---|---|---|---|
| Scopus | … | … | … | … |
| Web of Science | … | … | … | … |
| IEEE Xplore | … | … | … | … |
| ACM Digital Library | … | … | … | … |
| Google Scholar | … | … | … | … |
| SciELO | … | … | … | … |

Criterios de inclusión/exclusión y diagrama de flujo (identificados → cribados → incluidos). Luego la **matriz de
12–20 trabajos en 5 ejes**, por ejemplo:

| Trabajo | Dominio | Señal/modelo | Evaluación temporal (as-of) | Arranque en frío | Reproducibilidad |
|---|---|---|---|---|---|
| Ji et al. 2023 | general | — | fuga de datos offline | — | — |
| Steck 2010 | general | MNAR | — | — | — |
| Schnabel et al. 2016 | general | IPS/debiasing | — | — | — |
| … | | | | | |

Incluir al menos Ji et al. (2023), Schnabel et al. (2016), Steck (2010) y Wang et al. (2024).
