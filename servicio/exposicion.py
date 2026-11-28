# registro de exposicion (H-10, gold_exposure_log).
#
# cada vez que el servicio muestra una lista, se guarda una fila por item: quien la recibio, cuando, con que modelo
# y en que posicion. es lo que faltaba para medir en un piloto si la recomendacion cambia la conducta del proveedor,
# y no solo si oferto a algo que ya hacia (limitacion declarada en las fases 2 y 3). tambien deja la traza de que
# modelo sirvio cada recomendacion (H-07).

import datetime as dt
import secrets


def registrar(con, salida, version, ahora=None):
    # salida es lo que devuelve Recomendador.recomendar; version es Recomendador.version()
    ahora = ahora or dt.datetime.now()
    if not salida.get("recomendaciones"):
        return None
    exp_id = secrets.token_hex(8)
    corte = salida["corte"]
    sha = version["shas"].get(corte, "")
    filas = [[exp_id, ahora, salida["actor_id"], salida["lunes"], corte, version["modelo"], sha,
              r["posicion"], r["item_key"], r["puntaje"]] for r in salida["recomendaciones"]]
    con.executemany(
        "insert into exposicion values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", filas)
    return exp_id


def de_actor(con, actor_id):
    return con.execute(
        "select ts, lunes, corte, posicion, item_key, puntaje from exposicion "
        "where actor_id = ? order by ts desc, posicion", [actor_id]).to_arrow_table().to_pylist()
