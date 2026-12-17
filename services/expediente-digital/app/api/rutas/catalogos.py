"""Consulta del catálogo postal oficial para el formulario de domicilio."""

import re

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencias import actor
from app.general.domicilios import MENSAJE_CODIGO_INEXISTENTE
from app.infraestructura.catalogos import postal

router = APIRouter(prefix="/interno/v1/catalogos", tags=["catalogos"])


@router.get("/codigo-postal/{codigo}")
def codigo_postal(codigo: str, _quien: dict = Depends(actor)):
    if not re.fullmatch(r"\d{5}", codigo.strip()):
        raise HTTPException(status_code=422, detail="El código postal lleva 5 dígitos")
    asentamientos = postal.consultar(codigo)
    if asentamientos is None:
        raise HTTPException(status_code=503, detail="El catálogo postal no está disponible")
    if not asentamientos:
        raise HTTPException(status_code=404, detail=MENSAJE_CODIGO_INEXISTENTE)
    primero = asentamientos[0]
    return {
        "codigo_postal": codigo.strip(),
        "estado": primero.estado,
        "municipio": primero.municipio,
        "ciudad": primero.ciudad,
        "asentamientos": [{"nombre": item.nombre, "tipo": item.tipo} for item in asentamientos],
    }
