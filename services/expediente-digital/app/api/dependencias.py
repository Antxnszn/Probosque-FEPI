from hmac import compare_digest

from fastapi import Header, HTTPException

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


def exige_identidad(quien: dict, puestos: set[str]) -> None:
    """Comprueba el puesto y que la petición identifique al responsable."""
    exige(quien, puestos)
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def acceso_finanzas(quien: dict) -> None:
    exige_identidad(quien, {"administracion_finanzas"})


def acceso_seguimiento(quien: dict) -> None:
    exige_identidad(quien, {"seguimiento"})


def acceso_tecnica(quien: dict) -> None:
    exige_identidad(quien, {"area_tecnica"})


def acceso_delegacion(quien: dict) -> None:
    exige(quien, {"delegacion"})
    if not quien["id"] or not quien.get("delegacion"):
        raise HTTPException(status_code=403, detail="Falta la delegación")


def acceso_comite(quien: dict) -> None:
    exige_identidad(quien, {"comite"})


def acceso_pedidos(quien: dict, puesto: str) -> None:
    exige_identidad(quien, {puesto})
    if puesto == "delegacion" and not quien.get("delegacion"):
        raise HTTPException(status_code=403, detail="Falta la delegación")


def acceso_archivo(quien: dict) -> None:
    exige(quien, {"gestion_documental", "uippe"})


def servicio(quien: dict, puestos: set[str]) -> None:
    if quien["clase"] != "servicio" or quien["puesto"] not in puestos:
        raise HTTPException(status_code=403, detail="Se requiere un servicio interno autorizado")


def exige_lista(quien: dict) -> None:
    if quien.get("clase") != "personal" or quien.get("puesto") not in {"area_tecnica", "comite"}:
        raise HTTPException(status_code=403, detail="Esta lista es del área técnica y del comité")


def exigir_vista(fila, quien: dict):
    from app.general.acceso import puede_ver

    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return fila


def exigir_borrador(fila, quien: dict) -> None:
    from app.general.acceso import puede_editar

    exige(quien, {"solicitante"})
    if not puede_editar(fila, quien):
        raise HTTPException(status_code=409, detail="Esta solicitud ya no se puede modificar")


def exigir_enviada(fila, quien: dict) -> None:
    exige(quien, {"delegacion"})
    if fila.delegacion != quien["delegacion"] or fila.estado != "enviada":
        raise HTTPException(
            status_code=409,
            detail="Solo se recibe o se pide corrección si la solicitud está enviada y es de esa delegación",
        )
