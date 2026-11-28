# Respaldo y restauración (Fase 4)

Fecha: 2026-11-12. Qué se respalda, cada cuánto y cómo se reconstruye lo que no se respalda.

## Qué se respalda y qué se reconstruye

| Carpeta | Respaldo | Por qué |
|---|---|---|
| `data/bronze/` | Sí, manual a disco externo | Son los archivos originales de CONOSCE y REMYPE. El portal los actualiza hacia atrás, así que un snapshot perdido no se recupera. |
| `data/manifests/` | Sí | Son el sha-256 de cada archivo de bronze; sin ellos no se puede verificar que bronze no cambió. |
| `data/servicio/servicio.duckdb` | Sí, cifrado | Es el único estado propio del servicio: sesiones, log de exposición y onboarding. El log de exposición es el insumo del piloto y no se reconstruye. |
| `data/staging/`, `data/silver/`, `data/gold/` | No | Se reconstruyen desde bronze con `make ingesta plata oro texto features`. |
| `data/experimentos/` | Sí (los modelos) | Reentrenar M2 toma varios minutos; conviene respaldar los `.txt` del modelo para servir sin reentrenar. |

## Cómo respaldar

Mensual, junto con el snapshot nuevo de bronze:

```
# copia incremental a un disco externo (ejemplo en Windows con robocopy)
robocopy data\bronze    E:\respaldo\bronze    /MIR
robocopy data\manifests E:\respaldo\manifests /MIR
robocopy data\experimentos\m2 E:\respaldo\m2  /MIR
```

La base del servicio se respalda cifrada, porque el log de exposición revela a qué postuló cada RUC:

```
# cifrar con 7-Zip y contraseña antes de copiar
7z a -p -mhe=on E:\respaldo\servicio.7z data\servicio\servicio.duckdb
```

## Cómo restaurar

1. Copiar de vuelta `data/bronze` y `data/manifests`.
2. `make verificar` — comprueba que cada archivo de bronze coincide con su sha-256.
3. `make ingesta plata oro texto features` — reconstruye staging, plata, oro y las features (unos 30 minutos en total).
4. Copiar de vuelta los modelos de `data/experimentos/m2` (o reentrenar con `make m2`).
5. Descifrar y copiar `data/servicio/servicio.duckdb` si se quiere conservar el log de exposición; si no, el servicio crea una base vacía al arrancar.

## Prueba de restauración

El `make test-determinismo` ya reconstruye toda la capa plata desde bronze en una carpeta temporal y la compara byte a byte con `data/silver`. Es la garantía de que el paso 3 reproduce lo mismo. Conviene correrlo después de cada restauración real.
