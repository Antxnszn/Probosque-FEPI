"""Transporte de las rutas de trámite y de sus pasos de coordinación."""

from contextvars import ContextVar
from enum import Enum
from uuid import uuid4

import httpx
from fastapi import HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from app.config import fecha_operacion, settings
from app.identidades import poner_nombres
from app.modelos import Cuenta

_traza: ContextVar[str | None] = ContextVar("traza", default=None)


async def trazar(request: Request, call_next) -> Response:
    # Se asigna en el borde de la plataforma, sin confiar en identidad o trazas del navegador.
    identificador = uuid4().hex
    token = _traza.set(identificador)
    try:
        respuesta = await call_next(request)
        respuesta.headers["X-Request-ID"] = identificador
        return respuesta
    finally:
        _traza.reset(token)


def cabeceras(cuenta: Cuenta | None) -> dict[str, str]:
    return {
        "X-Request-ID": _traza.get() or uuid4().hex,
        "X-Interno": settings.interno_token,
        "X-Usuario-Id": str(cuenta.id if cuenta else 0),
        "X-Clase": cuenta.clase if cuenta else "",
        "X-Puesto": cuenta.puesto or "" if cuenta else "",
        "X-Delegacion": cuenta.delegacion or "" if cuenta else "",
    }


def datos_json(respuesta: httpx.Response):
    try:
        return respuesta.json()
    except ValueError as exc:
        raise HTTPException(502, "Respuesta interna sin JSON válido") from exc


class Servicio(Enum):
    CONVOCATORIAS = "Convocatorias"
    EXPEDIENTE = "Expediente digital"
    DICTAMINACION = "Dictaminación"
    FORMALIZACION = "Formalización y Seguimiento"
    METRICAS = "Métricas y Cierre"

    async def solicitar(
        self,
        method: str,
        ruta: str,
        cuenta: Cuenta | None,
        cuerpo: dict | None = None,
        archivos: list[tuple] | None = None,
        params: dict | None = None,
        *,
        espera: int = 60,
        operacion_id: str = "",
        servicio: bool = False,
    ) -> httpx.Response:
        headers = cabeceras(cuenta)
        if servicio:
            headers.update(
                {"X-Usuario-Id": "0", "X-Clase": "servicio", "X-Puesto": "orquestador", "X-Delegacion": ""}
            )
        if operacion_id:
            headers["X-Operacion-ID"] = operacion_id
        if self is Servicio.CONVOCATORIAS:
            origen = settings.convocatorias_url
            headers["X-Fecha-Operacion"] = fecha_operacion()["valor"]
        elif self is Servicio.DICTAMINACION:
            origen = settings.dictaminacion_url
        elif self is Servicio.FORMALIZACION:
            origen = settings.formalizacion_seguimiento_url
        elif self is Servicio.METRICAS:
            origen = settings.metricas_cierre_url
        else:
            origen = settings.expediente_digital_url
        opciones = {"json": cuerpo, "files": archivos, "params": params}
        async with httpx.AsyncClient(timeout=espera) as cliente:
            return await cliente.request(
                method,
                f"{origen}{ruta}",
                headers=headers,
                **{clave: valor for clave, valor in opciones.items() if valor is not None},
            )

    async def reenviar(
        self,
        method: str,
        ruta: str,
        cuenta: Cuenta | None,
        cuerpo: dict | None = None,
        archivos: list[tuple] | None = None,
        params: dict | None = None,
    ) -> Response:
        try:
            respuesta = await self.solicitar(method, ruta, cuenta, cuerpo, archivos, params)
        except httpx.HTTPError as exc:
            detalle = f"{self.value} no responde: {exc.__class__.__name__}"
            return JSONResponse(status_code=503, content={"detail": detalle})
        tipo = respuesta.headers.get("content-type", "")
        if "application/json" in tipo and respuesta.status_code != 204:
            datos = datos_json(respuesta)
            if respuesta.status_code < 300:
                datos = poner_nombres(datos)
            return JSONResponse(status_code=respuesta.status_code, content=datos)
        cabecera = {}
        if respuesta.headers.get("content-disposition"):
            cabecera["content-disposition"] = respuesta.headers["content-disposition"]
        return Response(
            content=respuesta.content, status_code=respuesta.status_code, media_type=tipo, headers=cabecera
        )


reenviar = Servicio.CONVOCATORIAS.reenviar
pedir = Servicio.EXPEDIENTE.reenviar
reenviar_dictaminacion = Servicio.DICTAMINACION.reenviar
reenviar_formalizacion = Servicio.FORMALIZACION.reenviar
reenviar_metricas = Servicio.METRICAS.reenviar


async def empaquetar(subida: UploadFile, campo: str) -> tuple:
    contenido = await subida.read()
    if len(contenido) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo pasa de 20 MB")
    return campo, (subida.filename or campo, contenido, subida.content_type or "application/octet-stream")
