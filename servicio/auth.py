# autenticacion del servicio (ADR-008).
#
# el RUC no es una credencial: no basta con conocer un RUC para recibir sus recomendaciones. se emite un token
# aleatorio asociado a un actor_id y toda consulta sale del token, nunca de un RUC que venga en la peticion. asi no
# hay BOLA (OWASP API Security): un proveedor solo puede pedir lo suyo. el token se guarda como sha-256, igual que
# una contrasena; el valor en claro se muestra una sola vez al emitirlo.
#
# emitir el token es el punto donde, en un servicio real, iria la verificacion de que el usuario representa a ese
# RUC (clave SOL, firma, etc.). aqui, en el piloto local, esa verificacion esta fuera de alcance y se deja marcada.

import datetime as dt
import hashlib
import secrets


HORAS_VALIDO = 12


def _sha(token):
    return hashlib.sha256(token.encode()).hexdigest()


def emitir(con, actor_id, horas=HORAS_VALIDO, ahora=None):
    # crea una sesion para el actor y devuelve el token en claro (no se vuelve a poder leer)
    ahora = ahora or dt.datetime.now()
    token = secrets.token_urlsafe(32)
    con.execute("insert into sesiones values (?, ?, ?, ?, false)",
                [_sha(token), actor_id, ahora, ahora + dt.timedelta(hours=horas)])
    return token


def actor_del_token(con, token, ahora=None):
    # devuelve el actor_id si el token existe, no esta revocado y no vencio; si no, None
    ahora = ahora or dt.datetime.now()
    fila = con.execute(
        "select actor_id from sesiones where token_sha256 = ? and not revocada and expira > ?",
        [_sha(token), ahora]).fetchone()
    return fila[0] if fila else None


def revocar(con, token):
    con.execute("update sesiones set revocada = true where token_sha256 = ?", [_sha(token)])
