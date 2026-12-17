"""Comisión de Verificación Técnica del FIPASAHEM: integración y actos de campo."""

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.contratos import ActaComision, EmisionComision, IntegracionComision, ReversionJuridica
from app.api.dependencias import actor, exige
from app.api.errores import ejecutar
from app.aplicacion import actos_comision as casos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1/comisiones-psahem", tags=["comision-psahem"])

LECTURA = {"comite", "area_tecnica", "unidad_juridica", "uippe", "seguimiento", "administracion_finanzas"}
SERVICIOS = {"orquestador", "expediente-digital", "dictaminacion"}


def servicio(quien: dict) -> None:
    if quien["clase"] != "servicio" or quien["puesto"] not in SERVICIOS:
        raise HTTPException(status_code=403, detail="Se requiere un servicio interno autorizado")


def captura(quien: dict) -> None:
    if quien["clase"] == "servicio":
        servicio(quien)
    else:
        exige(quien, {"area_tecnica"})


def lectura(quien: dict) -> None:
    if quien["clase"] == "servicio" and quien["puesto"] in SERVICIOS:
        return
    exige(quien, LECTURA)


def _operacion(valor: str) -> str:
    if len(valor) > 64:
        raise HTTPException(status_code=422, detail="X-Operacion-ID excede 64 caracteres")
    return valor


@router.get("/integracion", response_model=IntegracionComision)
def integracion(programa: str = "PSA", quien: dict = Depends(actor)):
    lectura(quien)
    return casos.integracion(programa)


@router.post("/verificaciones", response_model=ActaComision)
def emitir(
    cuerpo: EmisionComision,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    captura(quien)
    datos = dict(cuerpo.contexto)
    datos["version"] = cuerpo.version
    return ejecutar(casos.emitir, db=db, datos=datos, actor=quien, operacion_id=_operacion(operacion_id))


@router.get("/verificaciones/{solicitud_id}", response_model=ActaComision | None)
def consultar(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    lectura(quien)
    return casos.consultar(db, solicitud_id)


@router.get("/verificaciones/{solicitud_id}/historial", response_model=list[ActaComision])
def historial(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    lectura(quien)
    return casos.historial(db, solicitud_id)


@router.post("/verificaciones/{solicitud_id}/reversion", response_model=ActaComision)
def revertir(
    solicitud_id: int,
    cuerpo: ReversionJuridica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    captura(quien)
    return ejecutar(casos.revertir, db=db, solicitud_id=solicitud_id, motivo=cuerpo.motivo, actor=quien,
                    operacion_id=_operacion(operacion_id))
