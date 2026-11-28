# almacen local del servicio: una sola base duckdb con las tres tablas que el servicio necesita.
#   sesiones    token (guardado como sha-256) -> actor_id, para autenticar
#   exposicion  cada recomendacion servida (H-10): quien, cuando, que items y en que posicion
#   onboarding  region y rubros declarados por un proveedor sin historial, para el piloto
#
# es local y de un solo proceso (ADR-001, ADR-009): no reemplaza una base de verdad, sirve para el piloto trazable.

import os

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(RAIZ, "data", "servicio", "servicio.duckdb")

ESQUEMA = """
create table if not exists sesiones (
    token_sha256 text primary key,
    actor_id     text not null,
    creada       timestamp not null,
    expira       timestamp not null,
    revocada     boolean not null default false
);
create table if not exists exposicion (
    exposicion_id text not null,
    ts            timestamp not null,
    actor_id      text not null,
    lunes         date not null,
    corte         text not null,
    modelo        text not null,
    modelo_sha    text not null,
    posicion      integer not null,
    item_key      text not null,
    puntaje       double not null
);
create table if not exists onboarding (
    actor_id    text primary key,
    region      text,
    rubros      text,
    declarado   timestamp not null
);
"""


class Almacen:
    def __init__(self, ruta=BASE):
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        self.ruta = ruta
        self.con = duckdb.connect(ruta)
        self.con.execute(ESQUEMA)

    def cerrar(self):
        self.con.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cerrar()
