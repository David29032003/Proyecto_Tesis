# API local del recomendador (fase 4, ADR-012). FastAPI.
#
# corre solo en local (127.0.0.1), no se expone a internet: el ADR-008 deja el servicio como implementacion de
# referencia y piloto, no como produccion. toda recomendacion sale del actor del token, nunca de un RUC en la
# peticion, y queda registrada en el log de exposicion.
#
#   uvicorn servicio.api:app --host 127.0.0.1 --port 8000
#
# endpoints:
#   GET  /salud                      estado y version del modelo servido
#   POST /sesion            {ruc}    emite un token para ese proveedor (demo; aqui iria la verificacion real)
#   GET  /recomendaciones?lunes&n    recomendaciones del proveedor del token (requiere Authorization: Bearer)
#   GET  /exposicion                 lo que se le ha mostrado al proveedor del token
#   POST /onboarding        {region} el proveedor declara su region para el piloto de arranque en frio

import os

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from servicio import auth, exposicion, onboarding
from servicio.almacen import Almacen
from servicio.recomendador import Recomendador

app = FastAPI(title="Recomendador de contrataciones MYPE (servicio local)", version="fase4")
_reco = Recomendador()
_ruta_base = os.environ.get("SERVICIO_DB")  # las pruebas apuntan a una base temporal


def almacen():
    with Almacen(_ruta_base) if _ruta_base else Almacen() as a:
        yield a


def actor_autenticado(almacen: Almacen = Depends(almacen), authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "falta el token: use Authorization: Bearer <token>")
    actor = auth.actor_del_token(almacen.con, authorization.removeprefix("Bearer ").strip())
    if actor is None:
        raise HTTPException(401, "token invalido o vencido")
    return actor


class SesionReq(BaseModel):
    ruc: str


class OnboardingReq(BaseModel):
    region: str
    rubros: list[str] | None = None


@app.get("/salud")
def salud():
    return {"estado": "ok", "version": _reco.version(), "lunes_disponibles": _reco.lunes_disponibles()}


@app.post("/sesion")
def sesion(req: SesionReq, almacen: Almacen = Depends(almacen)):
    # demo: emite el token sin verificar la identidad. en un servicio real, antes de esta linea iria la
    # comprobacion de que quien pide representa a ese RUC (ADR-008). no se expone fuera de local.
    ruc = req.ruc.strip()
    if not ruc:
        raise HTTPException(400, "falta el ruc")
    token = auth.emitir(almacen.con, ruc)
    return {"token": token, "ruc": ruc, "nota": "guarde el token: no se vuelve a mostrar"}


@app.get("/recomendaciones")
def recomendaciones(lunes: str, n: int = 10,
                    actor: str = Depends(actor_autenticado), almacen: Almacen = Depends(almacen)):
    if not 1 <= n <= 50:
        raise HTTPException(400, "n debe estar entre 1 y 50")
    # la region declarada se lee aca y se pasa al recomendador: la base del servicio ya esta abierta en esta
    # request y el lock de duckdb es por proceso (ADR-014)
    decl = onboarding.de_actor(almacen.con, actor) or {}
    try:
        salida = _reco.recomendar(actor, lunes, n,
                                  region=decl.get("region"), region_desde=decl.get("declarado"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    exp_id = exposicion.registrar(almacen.con, salida, _reco.version())
    salida["exposicion_id"] = exp_id
    return salida


@app.get("/exposicion")
def mi_exposicion(actor: str = Depends(actor_autenticado), almacen: Almacen = Depends(almacen)):
    return {"actor_id": actor, "exposicion": exposicion.de_actor(almacen.con, actor)}


@app.post("/onboarding")
def declarar_region(req: OnboardingReq,
                    actor: str = Depends(actor_autenticado), almacen: Almacen = Depends(almacen)):
    try:
        return onboarding.declarar(almacen.con, actor, req.region, req.rubros)
    except ValueError as e:
        raise HTTPException(400, str(e))
