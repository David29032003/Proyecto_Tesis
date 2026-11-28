# onboarding del proveedor sin historial (fases 2 y 3, confirmado en la 3b).
#
# un proveedor que nunca oferto no tiene perfil: M2 le da un NDCG@10 de 0.012, casi el azar. la fase 3b midio que
# el unico dato que ayuda es su region declarada (con ella el NDCG@10 sube catorce veces). M4 no se adopto, asi que
# el servicio sigue sirviendo M2; esto solo guarda la region y los rubros que el proveedor declara al registrarse,
# para alimentar el piloto que mediria esa mejora en linea. no cambia el modelo servido.

import datetime as dt

# departamentos del Peru, para validar la region declarada (misma lista que usa la capa de items)
DEPARTAMENTOS = {
    "AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA", "CALLAO", "CUSCO",
    "HUANCAVELICA", "HUANUCO", "ICA", "JUNIN", "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO",
    "MADRE DE DIOS", "MOQUEGUA", "PASCO", "PIURA", "PUNO", "SAN MARTIN", "TACNA", "TUMBES", "UCAYALI",
}


def normalizar_region(region):
    r = (region or "").strip().upper()
    return r if r in DEPARTAMENTOS else None


def declarar(con, actor_id, region, rubros=None, ahora=None):
    reg = normalizar_region(region)
    if reg is None:
        raise ValueError(f"region no reconocida: {region!r}. use un departamento del Peru")
    ahora = ahora or dt.datetime.now()
    rubros_txt = ",".join(rubros) if rubros else None
    con.execute(
        "insert or replace into onboarding values (?, ?, ?, ?)", [actor_id, reg, rubros_txt, ahora])
    return {"actor_id": actor_id, "region": reg, "rubros": rubros or []}


def de_actor(con, actor_id):
    fila = con.execute(
        "select actor_id, region, rubros, declarado from onboarding where actor_id = ?",
        [actor_id]).fetchone()
    if not fila:
        return None
    return {"actor_id": fila[0], "region": fila[1],
            "rubros": fila[2].split(",") if fila[2] else [], "declarado": fila[3]}
