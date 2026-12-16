from datetime import date

from hmac import compare_digest

from fastapi import Header, HTTPException

from app.infraestructura.configuracion import settings


def actor(
    x_interno: str = Header(default=""),
    x_usuario_id: str = Header(default="0"),
    x_clase: str = Header(default=""),
    x_puesto: str = Header(default=""),
    x_delegacion: str = Header(default=""),
    x_fecha_operacion: date | None = Header(default=None),
) -> dict:
    if not compare_digest(x_interno, settings.interno_token):
        raise HTTPException(status_code=401, detail="Llamada interna rechazada")
    return {
        "id": int(x_usuario_id or 0),
        "clase": x_clase,
        "puesto": x_puesto,
        "delegacion": x_delegacion,
        "fecha_operacion": x_fecha_operacion,
    }


def exige(quien: dict, puestos: set[str]) -> None:
    if quien["clase"] != "personal" or quien["puesto"] not in puestos:
        raise HTTPException(status_code=403, detail="Este puesto no puede hacer esa operación")
