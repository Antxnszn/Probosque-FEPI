from hmac import compare_digest

from fastapi import Depends, Header, HTTPException

from app.infraestructura.configuracion import settings


def actor(
    x_interno: str = Header(default=""),
    x_usuario_id: str = Header(default="0"),
    x_clase: str = Header(default=""),
    x_puesto: str = Header(default=""),
    x_delegacion: str = Header(default=""),
) -> dict:
    if not compare_digest(x_interno, settings.interno_token):
        raise HTTPException(status_code=401, detail="Llamada interna rechazada")
    return {
        "id": int(x_usuario_id or 0),
        "clase": x_clase,
        "puesto": x_puesto,
        "delegacion": x_delegacion,
    }


def exige(quien: dict, puestos: set[str]) -> None:
    if quien["clase"] == "solicitante" and "solicitante" in puestos:
        return
    if quien["clase"] != "personal" or quien["puesto"] not in puestos:
        raise HTTPException(status_code=403, detail="Este puesto no puede hacer esa operación")



def expediente(quien: dict = Depends(actor)) -> None:
    """Solo el servicio custodio puede solicitar una evaluación de los hechos del expediente."""
    if quien["clase"] != "servicio" or quien["puesto"] != "expediente-digital":
        raise HTTPException(status_code=403, detail="Se requiere el servicio de expediente")
