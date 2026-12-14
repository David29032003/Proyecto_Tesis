# Paridad servicio ↔ evaluación — caso mínimo (dictamen G3)

> Generado por `servicio/paridad.py` (`make paridad-servicio`). Comprueba que el recomendador que sirve reproduce
> exactamente el orden y los puntajes de la evaluación offline. La prueba automática equivalente está en
> `tests/integracion/test_paridad_servicio.py`.

## Caso

| | |
|---|---|
| Proveedor (seudónimo HMAC-SHA-256) | `016e6e1b9ad92de2` |
| Lunes de decisión | 2025-06-02 |
| Corte | C1 |
| Modelo servido | M2 |
| Huella SHA-256 del modelo (`modelo_C1.txt`) | `5ea7ccea004d0a6ba252053205e94131d79db3d22a312a743987113d46ab6d41` |
| Nº de candidatos del proveedor ese lunes | 1357 |

El proveedor tiene historial as-of t, así que ambos caminos usan M2 (sin el enrutador de frío). El seudónimo se
calcula con clave secreta local (no publicada); el `actor_id` interno no aparece.

## Top-10: servido vs evaluación

| Pos | item_key | Puntaje servido (4 dec) | Puntaje evaluación (6 dec) | Coincide |
|---:|---|---:|---:|:---:|
| 1 | `1121690-1` | 4.8301 | 4.830144 | sí |
| 2 | `1121699-1` | 4.8301 | 4.830144 | sí |
| 3 | `1121717-1` | 4.7966 | 4.796584 | sí |
| 4 | `1120179-1` | 3.0877 | 3.087747 | sí |
| 5 | `1119726-1` | 2.9464 | 2.946433 | sí |
| 6 | `1119749-1` | 2.4975 | 2.497543 | sí |
| 7 | `1120748-1` | 1.8729 | 1.872905 | sí |
| 8 | `1117946-1` | 1.8124 | 1.812394 | sí |
| 9 | `1120991-1` | 1.6914 | 1.691413 | sí |
| 10 | `1121681-1` | 1.4785 | 1.478520 | sí |

## Veredicto

- **Orden idéntico:** sí.
- **Puntajes:** a precisión completa el servicio y la evaluación aplican el mismo `puntaje_m2` sobre las mismas
  features del mismo modelo, de modo que el puntaje interno es **el mismo**; el servicio solo **redondea a 4
  decimales** el valor que muestra. La diferencia máxima entre el puntaje servido y el de la evaluación redondeado a
  4 decimales es **0.0e+00** (0 = coincidencia exacta a esa precisión).

Servir reproduce lo que se evaluó (ADR-010): el modelo de cada corte se entrenó solo con lo anterior al corte, el
conjunto de candidatos sale de `items_abiertos(t)` menos las reglas duras, y el desempate estable por `item_key` es
el mismo que usa `ev.matriz`. No hay fuga entre evaluación y servicio.
