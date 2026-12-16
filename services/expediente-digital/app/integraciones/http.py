"""Cliente de decisiones internas. Las solicitudes usan un origen configurado y nunca siguen redirecciones."""

import json
from http.client import HTTPConnection, HTTPException as ErrorHTTP, HTTPSConnection
from typing import TypeVar
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import TypeAdapter, ValidationError

from app.config import settings

T = TypeVar("T")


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


def evaluar(origen: str, ruta: str, datos: list | dict, contrato: TypeAdapter[T]) -> T:
    cabeceras = {
        "Content-Type": "application/json",
        "X-Interno": settings.interno_token,
        "X-Clase": "servicio",
        "X-Puesto": "expediente-digital",
    }
    try:
        cuerpo = json.dumps(datos, allow_nan=False, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, "Datos del expediente no representables") from exc
    try:
        estado, respuesta = enviar(origen, "/interno/v1" + ruta, cuerpo, cabeceras)
    except (OSError, ErrorHTTP) as exc:
        raise HTTPException(503, "El servicio de evaluación no responde") from exc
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
