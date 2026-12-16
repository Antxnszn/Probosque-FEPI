from fastapi import FastAPI
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError

from app.config import settings
from app.integraciones.http import trazar
from app.general.errores import Conflicto, DatoInvalido
from app.solicitudes import router as solicitudes_router
from app.comite import router as comite_router
from app.formalizacion import router as formalizacion_router
from app.entregas import router as entregas_router
from app.pedidos import router as pedidos_router
from app.seguimiento import router as seguimiento_router
from app.cierre import router as cierre_router
from app.presupuesto import router as presupuesto_router
from app.reintegro import router as reintegro_router

app = FastAPI(
    title=settings.nombre,
    version="0.1.0",
    description="REQ-02. Postulación, registro de solicitud y expediente digital.",
)
app.middleware("http")(trazar)
app.include_router(solicitudes_router)
app.include_router(comite_router)
app.include_router(formalizacion_router)
app.include_router(entregas_router)
app.include_router(pedidos_router)
app.include_router(seguimiento_router)
app.include_router(cierre_router)
app.include_router(presupuesto_router)
app.include_router(reintegro_router)


@app.exception_handler(DatoInvalido)
async def dato_invalido(_request, exc: DatoInvalido):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(Conflicto)
async def conflicto(_request, exc: Conflicto):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


def estado_bus() -> str:
    try:
        cliente = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        cliente.ping()
        return "disponible"
    except RedisError:
        return "no_disponible"


@app.get("/health", tags=["sistema"])
async def health():
    return {
        "estado": "disponible",
        "servicio": settings.servicio,
        "requisito": settings.requisito,
        "nombre": settings.nombre,
        "bus": estado_bus(),
    }


@app.api_route("/api/expediente-digital/v1/pendiente", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], tags=["negocio"])
async def pendiente():
    return JSONResponse(
        status_code=501,
        content={
            "codigo": "PENDIENTE",
            "servicio": settings.servicio,
            "requisito": settings.requisito,
            "mensaje": "La operación de este servicio todavía no está implementada.",
        },
    )


@app.post("/interno/v1/bus/eco", tags=["bus"])
async def eco_bus():
    canal = "fepi.bus.expediente-digital"
    try:
        cliente = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        identificador = cliente.xadd(canal, {"origen": settings.servicio, "tipo": "prueba"})
        reciente = cliente.xrevrange(canal, count=1)
    except RedisError as exc:
        return JSONResponse(
            status_code=503,
            content={"codigo": "BUS_NO_DISPONIBLE", "servicio": settings.servicio, "detalle": str(exc)},
        )
    leido = reciente[0][0].decode() if reciente else None
    publicado = identificador.decode()
    return {
        "servicio": settings.servicio,
        "canal": canal,
        "publicado": publicado,
        "leido": leido,
        "ida_y_vuelta": publicado == leido,
    }
