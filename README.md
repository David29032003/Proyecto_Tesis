# Recomendador de contrataciones públicas para MYPE

Proyecto de tesis: un sistema que recomienda a cada proveedor (por su RUC) los procedimientos de contratación del Estado peruano a los que le conviene postular. Usa los datos abiertos de CONOSCE (OECE), el REMYPE (MTPE) y el padrón reducido del RUC (SUNAT). Todo corre en local, con Parquet y DuckDB.

**Estado:** Fases 0 a 7 cerradas. Cada una tiene su resumen en `docs/fase<n>/README.md`:

| Fase | Qué cubre | Cierre |
|---|---|---|
| 0 | Fuentes, condiciones de uso y decisión de producto | 2026-10-18 |
| 1 | Bronze y plata: ingesta, contratos, reglas as-of | 2026-10-24 |
| 2 | Oro y protocolo de evaluación; referencias, M0 y M1 | 2026-10-25 |
| 3 | Elegibilidad y ranker: **M2 adoptado**, ablación, M3 rechazado | 2026-10-25 |
| 3b | Prueba de fuga, frecuencia de decisión, arranque en frío | 2026-10-28 |
| 4 | Servicio local, seguridad y modelo de amenazas | 2026-11-12 |
| 5 | Decisión de nube: **se sigue local**, ningún criterio del ADR-009 se cumple | 2026-11-12 |
| 6 | Región declarada del padrón SUNAT (**M4 adoptado**) y embeddings densos | 2026-11-12 |
| 7 | BM25 (cierre del estudio de texto) y reordenamiento por diversidad con MMR | 2026-11-27 |

## La escalera de modelos

Cada modelo tiene que ganarle al anterior con un criterio escrito antes de correrlo (ADR-007, ADR-010).

| Modelo | Qué es | NDCG@10 en C1–C4 | Decisión |
|---|---|---|---|
| aleatorio | orden al azar, determinista | 0.0030 | piso |
| M0 | popularidad segmentada + recencia | — | piso de comparación |
| M1 | contenido: texto, rubro, entidad, región, monto | 0.4147 | baseline B |
| **M2** | LightGBM LambdaRank sobre 44 features proveedor × ítem | **0.4976** | **adoptado** |
| M3 | dos torres (embeddings aprendidos) | 0.2821 | rechazado, −43 % |
| **M4** | ranker para proveedores sin historial, con la región declarada | 0.0889 en C5 frío (vs 0.0123) | **adoptado** (ADR-014) |
| M5a | M2 más una feature de embeddings densos | 0.5033 | rechazado: +1.1 %, el criterio pedía 5 % |
| M5b | embeddings densos en lugar del TF-IDF | 0.4865 | rechazado, −2.2 % |
| M6a | M2 más una feature de BM25 | 0.5002 | rechazado: +0.5 % |
| M6b | BM25 en lugar del coseno TF-IDF | 0.4900 | rechazado, −1.5 % |
| M7 | MMR: reordenamiento por diversidad sobre M2 | 0.4933 | capa opcional (λ=0.7: +14 % diversidad, −0.9 % NDCG) |

Los resultados completos están en `docs/fase2/resultados.md`, `docs/fase3/resultados.md`, `docs/fase3b/resultados.md`, `docs/fase6/resultados.md` y `docs/fase7/resultados.md`, todos generados con `make reporte`.

## Estructura

```
contracts/sources/   contratos de cada fuente de bronze (esquema y validaciones)
rules/               reglas de elegibilidad versionadas (v1.yaml, v2.yaml)
data/
  bronze/<fuente>/snapshot=<fecha>/   archivos originales, sin modificar (solo lectura)
  manifests/                          url, fecha, tamaño y sha-256 de cada archivo de bronze
  staging/                            bronze validado contra su contrato
  silver/                             tablas limpias y versionadas (dbt + pandera)
  gold/                               candidatos, consultas, perfiles, features, texto, embeddings, padron
  experimentos/<nombre>/              resumen.json, registro.json y metricas por consulta
docs/
  adr/                 decisiones de arquitectura (ADR-001 a ADR-017)
  fase0..fase7/        resumen y resultados de cada fase
  referencias/         informe de auditoría y diagrama
pipelines/           bronze -> staging -> plata -> oro, mas protocolo, manifest, padron y SBOM
ml/                  texto, embeddings, features, modelos, dos torres, frio, mmr, evaluacion, experimento, reporte
servicio/            API local, onboarding, recomendador y tablero (fase 4)
tests/               unit, temporal, elegibilidad e integracion (82 pruebas)
notebooks/           EDA de la fase 0
```

## Cómo correrlo

Requiere Python 3.10 o más. Las versiones exactas con las que se construyó cada capa están en `requirements.lock`.

```bash
pip install -e .
```

El pipeline completo, en orden. Cada paso deja su huella (sha-256 y `run_id`) para que el siguiente sea verificable.

```bash
make verificar
```

```bash
make ingesta FUENTE=pac
```

```bash
make plata
```

```bash
make oro texto features
```

```bash
make modelos fase3b reporte
```

Atajos: `make todo` cubre bronze a plata con sus pruebas, y `make evaluacion` cubre oro a reporte. Los tiempos de cada paso están comentados en el `Makefile`.

### Pasos que necesitan una descarga aparte

- `make padron` procesa el padrón reducido del RUC de SUNAT, que da la región de los proveedores sin historial (ADR-014). El ZIP se descarga a mano de [la página de SUNAT](https://orientacion.sunat.gob.pe/padron-reducido-del-ruc-para-descarga) a `data/bronze/sunat/snapshot=<fecha>/` y se registra con `make verificar`.
- `make embeddings` necesita el modelo `intfloat/multilingual-e5-small` en la caché local de Hugging Face. Se descarga una vez y después corre sin red (ADR-015).

### Servicio local

```bash
make api
```

```bash
make tablero
```

La API escucha solo en `127.0.0.1` y no se expone: el RUC no es una credencial (ADR-008, ADR-012).

## Pruebas

```bash
make test
```

Son unos 90 segundos. Revisan la ingesta, el manifest, las métricas, las reglas de elegibilidad, el servicio, el padrón y la disciplina temporal de la capa oro y de las features.

```bash
make test-determinismo
```

Reconstruye toda la capa plata desde bronze en una carpeta temporal y compara tabla por tabla. Tarda unos 10 minutos.

## Fuentes en bronze

- **Snapshot 2026-10-02:** PAC, convocatorias, adjudicaciones, ofertantes, proveedores (2018–2026), entidades contratantes y REMYPE (2 PDF de 2018).
- **Snapshot 2026-10-18:** procesos desiertos, procesos con nulidad, integrantes de consorcios (2018–2026) y sanciones (3 CSV).
- **Snapshot 2026-11-12:** padrón reducido del RUC de SUNAT (18 524 016 filas).

Son 95 archivos, todos con su sha-256 en `data/manifests/`. Detalle en `docs/fase0/dudas_temporales.md`.
