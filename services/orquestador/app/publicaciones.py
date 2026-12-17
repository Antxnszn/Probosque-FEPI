"""Saga de publicación de listas entre Expediente Digital y Convocatorias.

El identificador de operación se persiste antes de llamar a los servicios. Cada
receptor lo trata de forma idempotente, de modo que un reintento reanuda el
estado confirmado y no duplica resoluciones, movimientos ni listas.
"""

import hashlib
import json

import httpx
from fastapi.responses import JSONResponse

from app.modelos import Cuenta
from app.reenvio import Servicio, datos_json


def _huella(convocatoria_id: int, cuerpo: dict) -> str:
    datos = json.dumps({"convocatoria_id": convocatoria_id, "cuerpo": cuerpo}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(datos.encode("utf-8")).hexdigest()


async def publicar_con_recuperacion(convocatoria_id: int, cuerpo: dict, cuenta: Cuenta, programa: str):
    """Saga mínima: identifica la operación, confirma cada servicio y reanuda el estado pendiente."""
    from uuid import uuid4

    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    from app.db import SessionLocal
    from app.modelos import OperacionPublicacion

    huella = _huella(convocatoria_id, cuerpo)
    with SessionLocal() as db:
        op = db.scalar(select(OperacionPublicacion).where(OperacionPublicacion.huella == huella))
        if op is None:
            op = OperacionPublicacion(
                id=uuid4().hex,
                huella=huella,
                convocatoria_id=convocatoria_id,
                programa=programa,
                estado="pendiente",
                cuerpo=json.dumps(cuerpo, ensure_ascii=False),
            )
            db.add(op)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                op = db.scalar(select(OperacionPublicacion).where(OperacionPublicacion.huella == huella))
        if op.estado == "completado":
            return JSONResponse(status_code=200, content=json.loads(op.respuesta))
        operacion_id, estado, respuesta_expediente = op.id, op.estado, op.respuesta_expediente

    if estado == "pendiente":
        try:
            hecha = await Servicio.EXPEDIENTE.solicitar(
                "POST",
                f"/interno/v1/comite/convocatorias/{convocatoria_id}/publicar-listas",
                cuenta,
                cuerpo,
                operacion_id=operacion_id,
            )
        except httpx.HTTPError:
            return JSONResponse(status_code=503, content={"detail": "Expediente digital no responde"})
        if hecha.status_code >= 300:
            detalle = "No se pudo publicar la lista"
            if "application/json" in hecha.headers.get("content-type", ""):
                detalle = datos_json(hecha).get("detail") or detalle
            return JSONResponse(status_code=hecha.status_code, content={"detail": detalle})
        respuesta_expediente = hecha.text
        with SessionLocal() as db:
            actual = db.get(OperacionPublicacion, operacion_id)
            actual.respuesta_expediente = respuesta_expediente
            actual.estado = "expediente_confirmado"
            actual.intentos += 1
            db.commit()

    try:
        confirmada = await Servicio.CONVOCATORIAS.solicitar(
            "POST",
            f"/interno/v1/convocatorias/{convocatoria_id}/listas",
            cuenta,
            json.loads(respuesta_expediente),
            operacion_id=operacion_id,
        )
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"detail": "Convocatorias no responde"})
    if confirmada.status_code >= 300:
        detalle = "No se pudo guardar la publicación"
        if "application/json" in confirmada.headers.get("content-type", ""):
            detalle = datos_json(confirmada).get("detail") or detalle
        return JSONResponse(status_code=confirmada.status_code, content={"detail": detalle})
    with SessionLocal() as db:
        actual = db.get(OperacionPublicacion, operacion_id)
        actual.estado = "completado"
        actual.respuesta = confirmada.text
        actual.intentos += 1
        db.commit()
    return JSONResponse(status_code=confirmada.status_code, content=datos_json(confirmada))
