"""Rutas de sistema: salud, marcador de pendientes y eco del bus."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError

from app.infraestructura.configuracion import settings

router = APIRouter()


def estado_bus() -> str:
    try:
        cliente = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        cliente.ping()
        return "disponible"
    except RedisError:
        return "no_disponible"


@router.get("/health", tags=["sistema"])
async def health():
    return {
        "estado": "disponible",
        "servicio": settings.servicio,
        "requisito": settings.requisito,
        "nombre": settings.nombre,
        "bus": estado_bus(),
    }


@router.api_route(
    "/api/formalizacion-seguimiento/v1/pendiente",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    tags=["negocio"],
)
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


@router.post("/interno/v1/bus/eco", tags=["bus"])
async def eco_bus():
    canal = "fepi.bus.formalizacion-seguimiento"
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
