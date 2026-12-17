"""Resoluciones del Comité: emisión, publicación, consulta, reversión e importación."""

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.contratos import (
    ActaResolucion,
    EmisionResolucion,
    ImportacionJuridica,
    PublicacionConfirmada,
    ReconciliacionJuridica,
    ReversionImportacion,
    ReversionJuridica,
)
from app.api.dependencias import actor, exige
from app.api.errores import ejecutar
from app.aplicacion import actos_resolucion as casos
from app.general.listas import Publicacion
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["resoluciones"])

LECTURA = {
    "comite", "administracion_finanzas", "seguimiento", "area_tecnica",
    "coordinacion_delegaciones", "uippe", "unidad_juridica",
}
SERVICIOS = {"orquestador", "expediente-digital", "dictaminacion"}


def servicio(quien: dict, puestos: set[str] = SERVICIOS) -> None:
    if quien["clase"] != "servicio" or quien["puesto"] not in puestos:
        raise HTTPException(status_code=403, detail="Se requiere un servicio interno autorizado")


def lectura(quien: dict) -> None:
    if quien["clase"] == "servicio" and quien["puesto"] in SERVICIOS:
        return
    exige(quien, LECTURA)


def autoriza_comite(quien: dict) -> None:
    """El Comité actúa por la interfaz; los servicios internos ya autenticaron al usuario."""
    if quien["clase"] == "servicio":
        servicio(quien)
    else:
        exige(quien, {"comite"})


def _operacion(valor: str) -> str:
    if len(valor) > 64:
        raise HTTPException(status_code=422, detail="X-Operacion-ID excede 64 caracteres")
    return valor


@router.get("/resoluciones-comite/exportar")
def exportar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos.exportar(db)


@router.post("/resoluciones-comite/importar")
def importar(cuerpo: ImportacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien, {"orquestador", "expediente-digital"})
    return ejecutar(casos.importar, db=db, registros=cuerpo.registros, lote=cuerpo.lote, actor=quien)


@router.post("/resoluciones-comite/reconciliar")
def reconciliar(cuerpo: ReconciliacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos.reconciliar(db, cuerpo.registros)


@router.post("/resoluciones-comite/importar/revertir")
def revertir_importacion(
    cuerpo: ReversionImportacion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien)
    return ejecutar(casos.revertir_importacion, db=db, lote=cuerpo.lote, actor=quien,
                    operacion_id=_operacion(operacion_id))


@router.post("/resoluciones-comite", response_model=ActaResolucion)
def emitir(
    cuerpo: EmisionResolucion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    autoriza_comite(quien)
    datos = dict(cuerpo.contexto)
    datos["version"] = cuerpo.version
    datos["observaciones"] = cuerpo.observaciones
    datos["emisor"] = cuerpo.emisor
    return ejecutar(casos.emitir, db=db, datos=datos, actor=quien, operacion_id=_operacion(operacion_id))


@router.post("/resoluciones-comite/publicacion", response_model=PublicacionConfirmada)
def publicar(
    cuerpo: Publicacion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    autoriza_comite(quien)
    return ejecutar(casos.publicar, db=db, cuerpo=cuerpo, actor=quien, operacion_id=_operacion(operacion_id))


@router.get("/resoluciones-comite/{solicitud_id}", response_model=ActaResolucion | None)
def consultar(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    lectura(quien)
    return casos.consultar(db, solicitud_id)


@router.get("/resoluciones-comite/{solicitud_id}/historial", response_model=list[ActaResolucion])
def historial(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    lectura(quien)
    return casos.historial(db, solicitud_id)


@router.post("/resoluciones-comite/{solicitud_id}/reversion", response_model=ActaResolucion)
def revertir(
    solicitud_id: int,
    cuerpo: ReversionJuridica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    autoriza_comite(quien)
    return ejecutar(casos.revertir, db=db, solicitud_id=solicitud_id, motivo=cuerpo.motivo, actor=quien,
                    operacion_id=_operacion(operacion_id))
