"""Cliente de decisiones internas. Las solicitudes usan un origen configurado y nunca siguen redirecciones."""

import json
import logging
import re
from contextvars import ContextVar
from http.client import HTTPConnection, HTTPSConnection
from http.client import HTTPException as ErrorHTTP
from typing import TypeVar
from urllib.parse import urlsplit
from uuid import uuid4

from app.infraestructura.configuracion import settings
from fastapi import HTTPException, Request
from pydantic import TypeAdapter, ValidationError

T = TypeVar("T")
_traza: ContextVar[str | None] = ContextVar("traza", default=None)
_log = logging.getLogger(__name__)


async def trazar(request: Request, call_next):
    identificador = request.headers.get("X-Request-ID", "")
    if not re.fullmatch("[0-9a-f]{32}", identificador):
        identificador = uuid4().hex
    token = _traza.set(identificador)
    try:
        respuesta = await call_next(request)
        respuesta.headers["X-Request-ID"] = identificador
        return respuesta
    finally:
        _traza.reset(token)


def enviar(origen: str, ruta: str, cuerpo: bytes, cabeceras: dict[str, str]) -> tuple[int, bytes]:
    destino = urlsplit(origen)
    if not destino.hostname or destino.scheme not in {"http", "https"}:
        raise HTTPException(503, "Origen interno sin configurar")
    cliente = HTTPSConnection if destino.scheme == "https" else HTTPConnection
    conexion = cliente(destino.hostname, destino.port, timeout=settings.espera_evaluacion)
    try:
        conexion.request("POST", destino.path.rstrip("/") + ruta, body=cuerpo, headers=cabeceras)
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.read()
    finally:
        conexion.close()


def evaluar(
    origen: str, ruta: str, datos: list | dict, contrato: TypeAdapter[T],
    cabeceras_extra: dict[str, str] | None = None,
) -> T:
    cabeceras = {
        "Content-Type": "application/json",
        "X-Interno": settings.interno_token,
        "X-Request-ID": _traza.get() or uuid4().hex,
        "X-Clase": "servicio",
        "X-Puesto": "expediente-digital",
        **(cabeceras_extra or {}),
    }
    try:
        cuerpo = json.dumps(datos, allow_nan=False, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, "Datos del expediente no representables") from exc
    try:
        estado, respuesta = enviar(origen, "/interno/v1" + ruta, cuerpo, cabeceras)
    except (OSError, ErrorHTTP) as exc:
        raise HTTPException(503, "El servicio de evaluación no responde") from exc
    _log.info("peticion=%s operacion=%s estado=%d", cabeceras["X-Request-ID"], ruta, estado)
    if estado == 503:
        raise HTTPException(503, "Servicio de evaluación no disponible")
    if estado in {400, 401, 403, 404, 409, 422}:
        try:
            detalle = json.loads(respuesta)["detail"]
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(502, "Rechazo interno sin detalle válido") from exc
        raise HTTPException(estado, detalle)
    if estado != 200:
        raise HTTPException(502, "Respuesta inesperada del servicio de evaluación")
    try:
        return contrato.validate_json(respuesta, strict=True)
    except ValidationError as exc:
        raise HTTPException(502, "La evaluación no cumple el contrato interno") from exc


def verificar_referencias(recibidas: list[int], esperadas: list[int]) -> None:
    """Impide asociar una decisión incompleta, duplicada o ajena con una solicitud."""
    if recibidas != esperadas:
        raise HTTPException(502, "La evaluación no corresponde a los expedientes solicitados")
