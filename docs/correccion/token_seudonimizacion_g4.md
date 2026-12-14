# Token y seudonimización (dictamen G4)

Dos cosas: (1) la seudonimización de la evidencia pasa a HMAC con clave secreta (🛠️, hecho); (2) la reformulación
honesta de §3.12 sobre el alcance del token y el límite de autorización (✍️, bloque listo para pegar).

## 1. Seudonimización con HMAC-SHA-256 (hecho)

**Antes:** la evidencia por consulta identificaba al proveedor con `sha256('E3' || ruc)[:16]` — un hash **sin
clave**. Como el RUC peruano tiene ~18,5 M de valores posibles, cualquiera puede recorrerlos, hashearlos y revertir
el seudónimo: no protege nada.

**Ahora:** el identificador es `HMAC-SHA-256(clave, ruc)[:16]` con una **clave secreta local** en
`data/secreto_hmac.key` (generada una vez, 32 bytes aleatorios, **no versionada** — `.gitignore` incluye
`*.key`). Sin la clave el seudónimo no es reversible por fuerza bruta. Funciones `clave_hmac()` / `seudo()` en
`pipelines/medicion_fuga.py`, reutilizadas por todos los entregables de evidencia.

- Archivo heredado regenerado: `docs/correccion/metricas_por_consulta_protegidas.csv`
  (`python pipelines/reseudonimizar_g4.py`, o `make reseudonimizar-g4`).
- Verificación de que no cambia nada salvo el id: mismas **26 000** filas, mismos **11 499** proveedores y **medias
  de NDCG por corte idénticas** (C1 0,4729 / C2 0,4517 / C3 0,5516 / C4 0,5131). El Cuadro 7 se reproduce igual
  (`make reproducir-cuadro7`): el agrupamiento por proveedor es 1:1, así que el bootstrap particiona igual.
- El resto de la evidencia de esta corrección (segmentos B3, errores F3, frío pareado D2, fuga A3) ya se generó con
  HMAC desde el inicio. **No queda ningún hash reversible en los anexos.**

Nunca se publican el RUC ni la razón social ni el `actor_id` interno; solo el seudónimo HMAC.

## 2. Reformulación de §3.12 — alcance del token y BOLA (bloque LaTeX)

El manuscrito afirmaba más de lo que el piloto garantiza. El código es explícito: `POST /sesion {ruc}` **emite el
token sin verificar la identidad** (`servicio/api.py`: "demo: emite el token sin verificar la identidad; en un
servicio real, antes de esta línea iría la verificación real"). Lo que el token sí garantiza, y lo que no:

- **Sí (probado):** toda recomendación y toda exposición salen del **actor del token**, nunca de un RUC en la
  petición. Un token no puede leer los datos de otro proveedor. Lo cubren las pruebas `test_un_token_solo_sirve_para_su_actor`,
  `test_token_invalido_no_da_actor`, `test_token_vencido_no_sirve`, `test_token_revocado_no_sirve`,
  `test_exposicion_de_actor_solo_trae_lo_suyo` y `test_el_token_no_se_guarda_en_claro` (el token se guarda hasheado).
- **No:** el piloto **no verifica que quien pide el token sea el titular del RUC**. Emitir un token contra un RUC
  cualquiera es una autorización a nivel de objeto rota (BOLA): es el control que un despliegue real debe añadir
  antes de la emisión (p. ej. Clave SOL / firma digital / RUC+DNI del representante), no una propiedad del sistema
  actual.

```latex
% --- §3.12, reemplaza la afirmación de seguridad por este alcance acotado ---
El prototipo acota cada sesión a un \emph{token} opaco ligado a un único proveedor: toda recomendación y todo
registro de exposición se derivan del actor del token, y nunca de un RUC incluido en la petición. Un token no
concede acceso a los datos de otro proveedor; se guarda cifrado mediante resumen, caduca y puede revocarse
(verificado en la batería de pruebas del servicio). Este alcance es deliberadamente de \emph{referencia y piloto}:
la emisión del token en esta versión no verifica que quien lo solicita sea el titular del RUC, por lo que la
titularidad debe comprobarse con un mecanismo externo —por ejemplo Clave SOL, firma digital, o RUC junto al DNI del
representante— antes de emitirlo. Omitir esa verificación equivaldría a una autorización a nivel de objeto rota
(\emph{Broken Object Level Authorization}); su incorporación es un requisito explícito para un despliegue en
producción y queda fuera del alcance de este trabajo.

% --- seudonimización (donde se describa el anexo de evidencia) ---
Los identificadores de proveedor de los anexos de evaluación se seudonimizan con HMAC-SHA-256 bajo una clave
secreta no publicada, de modo que el seudónimo no es reversible por búsqueda exhaustiva sobre el espacio de RUC;
no se publica en ningún caso el RUC, la razón social ni el identificador interno.
```

## 3. Reproducir

```
make reseudonimizar-g4     # regenera el CSV con HMAC y verifica que el Cuadro 7 no cambia
make reproducir-cuadro7    # el Cuadro 7 sale idéntico
```
