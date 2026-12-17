"""Actos jurídicos: emisión, consulta, documento, reversión e importación."""

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.contratos import (
    ActaComite,
    ActoJuridico,
    ActoTecnico,
    DocumentoJuridico,
    EmisionJuridica,
    EmisionSesion,
    EmisionTecnica,
    ImportacionJuridica,
    ReconciliacionJuridica,
    ReversionImportacion,
    ReversionJuridica,
)
from app.api.dependencias import actor, exige
from app.api.errores import ejecutar
from app.aplicacion import actos_juridicos as casos
from app.aplicacion import actos_sesion as casos_sesion
from app.aplicacion import actos_tecnicos as casos_tecnicos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["dictamenes"])

LECTURA = {
    "unidad_juridica", "comite", "area_tecnica", "convocatorias",
    "coordinacion_delegaciones", "seguimiento", "administracion_finanzas", "uippe",
}
SERVICIOS = {"orquestador", "expediente-digital", "dictaminacion"}


def servicio(quien: dict, puestos: set[str] = SERVICIOS) -> None:
    if quien["clase"] != "servicio" or quien["puesto"] not in puestos:
        raise HTTPException(status_code=403, detail="Se requiere un servicio interno autorizado")


def lectura(quien: dict) -> None:
    if quien["clase"] == "servicio" and quien["puesto"] in SERVICIOS:
        return
    exige(quien, LECTURA)


def _operacion(valor: str) -> str:
    if len(valor) > 64:
        raise HTTPException(status_code=422, detail="X-Operacion-ID excede 64 caracteres")
    return valor


@router.get("/dictamenes-juridicos/exportar")
def exportar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos.exportar(db)


@router.post("/dictamenes-juridicos/importar")
def importar(cuerpo: ImportacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien, {"orquestador", "expediente-digital"})
    return ejecutar(casos.importar, db=db, registros=cuerpo.registros, lote=cuerpo.lote, actor=quien)


@router.post("/dictamenes-juridicos/reconciliar")
def reconciliar(cuerpo: ReconciliacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos.reconciliar(db, cuerpo.registros)


@router.post("/dictamenes-juridicos/importar/revertir")
def revertir_importacion(
    cuerpo: ReversionImportacion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien)
    return ejecutar(casos.revertir_importacion, db=db, lote=cuerpo.lote, actor=quien, operacion_id=_operacion(operacion_id))


@router.post("/dictamenes-juridicos", response_model=ActoJuridico)
def emitir(
    cuerpo: EmisionJuridica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"unidad_juridica"})
    return ejecutar(
        casos.emitir,
        db=db,
        datos_contexto=cuerpo.contexto,
        procede=cuerpo.procede,
        documentos=cuerpo.documentos,
        emisor=cuerpo.emisor,
        actor=quien,
        operacion_id=_operacion(operacion_id),
    )


@router.get("/dictamenes-juridicos/{solicitud_id}", response_model=ActoJuridico | None)
def consultar(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    lectura(quien)
    return casos.consultar(db, solicitud_id)


@router.post("/dictamenes-juridicos/{solicitud_id}/documento", response_model=ActoJuridico)
def documento(
    solicitud_id: int,
    cuerpo: DocumentoJuridico,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien, {"orquestador"})
    if not operacion_id:
        raise HTTPException(status_code=422, detail="Falta X-Operacion-ID")
    return ejecutar(
        casos.registrar_documento,
        db=db,
        solicitud_id=solicitud_id,
        documento_id=cuerpo.documento_id,
        ruta=cuerpo.ruta,
        huella=cuerpo.huella,
        actor=quien,
        operacion_id=_operacion(operacion_id),
    )


@router.post("/dictamenes-juridicos/{solicitud_id}/reversion", response_model=ActoJuridico)
def revertir(
    solicitud_id: int,
    cuerpo: ReversionJuridica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    if quien["clase"] != "servicio":
        exige(quien, {"unidad_juridica"})
    else:
        servicio(quien)
    return ejecutar(
        casos.revertir,
        db=db,
        solicitud_id=solicitud_id,
        motivo=cuerpo.motivo,
        actor=quien,
        operacion_id=_operacion(operacion_id),
    )


@router.get("/dictamenes-tecnicos/exportar")
def exportar_tecnico(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos_tecnicos.exportar(db)


@router.post("/dictamenes-tecnicos/importar")
def importar_tecnico(cuerpo: ImportacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien, {"orquestador", "expediente-digital"})
    return ejecutar(casos_tecnicos.importar, db=db, registros=cuerpo.registros, lote=cuerpo.lote, actor=quien)


@router.post("/dictamenes-tecnicos/reconciliar")
def reconciliar_tecnico(cuerpo: ReconciliacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos_tecnicos.reconciliar(db, cuerpo.registros)


@router.post("/dictamenes-tecnicos/importar/revertir")
def revertir_importacion_tecnica(
    cuerpo: ReversionImportacion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien)
    return ejecutar(casos_tecnicos.revertir_importacion, db=db, lote=cuerpo.lote, actor=quien,
                    operacion_id=_operacion(operacion_id))


@router.post("/dictamenes-tecnicos", response_model=ActoTecnico)
def emitir_tecnico(
    cuerpo: EmisionTecnica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"area_tecnica"})
    return ejecutar(
        casos_tecnicos.emitir,
        db=db,
        datos_contexto=cuerpo.contexto,
        datos_entrada=cuerpo.model_dump(exclude={"contexto"}),
        actor=quien,
        operacion_id=_operacion(operacion_id),
    )


@router.get("/dictamenes-tecnicos/{solicitud_id}", response_model=ActoTecnico | None)
def consultar_tecnico(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    lectura(quien)
    return casos_tecnicos.consultar(db, solicitud_id)


@router.post("/dictamenes-tecnicos/{solicitud_id}/documento", response_model=ActoTecnico)
def documento_tecnico(
    solicitud_id: int,
    cuerpo: DocumentoJuridico,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien, {"orquestador"})
    if not operacion_id:
        raise HTTPException(status_code=422, detail="Falta X-Operacion-ID")
    return ejecutar(
        casos_tecnicos.registrar_documento,
        db=db, solicitud_id=solicitud_id, documento_id=cuerpo.documento_id,
        ruta=cuerpo.ruta, huella_documento=cuerpo.huella, actor=quien,
        operacion_id=_operacion(operacion_id),
    )


@router.post("/dictamenes-tecnicos/{solicitud_id}/reversion", response_model=ActoTecnico)
def revertir_tecnico(
    solicitud_id: int,
    cuerpo: ReversionJuridica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    if quien["clase"] != "servicio":
        exige(quien, {"area_tecnica"})
    else:
        servicio(quien)
    return ejecutar(
        casos_tecnicos.revertir,
        db=db, solicitud_id=solicitud_id, motivo=cuerpo.motivo, actor=quien,
        operacion_id=_operacion(operacion_id),
    )


@router.get("/sesiones-comite/exportar")
def exportar_sesiones(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos_sesion.exportar(db)


@router.post("/sesiones-comite/importar")
def importar_sesiones(cuerpo: ImportacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien, {"orquestador", "expediente-digital"})
    return ejecutar(casos_sesion.importar, db=db, registros=cuerpo.registros, lote=cuerpo.lote, actor=quien)


@router.post("/sesiones-comite/reconciliar")
def reconciliar_sesiones(cuerpo: ReconciliacionJuridica, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien)
    return casos_sesion.reconciliar(db, cuerpo.registros)


@router.post("/sesiones-comite/importar/revertir")
def revertir_importacion_sesiones(
    cuerpo: ReversionImportacion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien)
    return ejecutar(casos_sesion.revertir_importacion, db=db, lote=cuerpo.lote, actor=quien,
                    operacion_id=_operacion(operacion_id))


@router.post("/sesiones-comite", response_model=ActaComite)
def emitir_sesion(
    cuerpo: EmisionSesion,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"comite"})
    return ejecutar(casos_sesion.emitir, db=db, datos=cuerpo.model_dump(), actor=quien,
                    operacion_id=_operacion(operacion_id))


@router.get("/sesiones-comite/{programa}/{sesion}/{acuerdo}", response_model=ActaComite | None)
def consultar_sesion(programa: str, sesion: str, acuerdo: str, db: Session = Depends(sesion),
                     quien: dict = Depends(actor)):
    lectura(quien)
    return casos_sesion.consultar(db, programa, sesion, acuerdo)


@router.post("/sesiones-comite/{programa}/{sesion}/{acuerdo}/reversion", response_model=ActaComite)
def revertir_sesion(
    programa: str,
    sesion: str,
    acuerdo: str,
    cuerpo: ReversionJuridica,
    operacion_id: str = Header(default="", alias="X-Operacion-ID"),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    if quien["clase"] != "servicio":
        exige(quien, {"comite"})
    else:
        servicio(quien)
    return ejecutar(casos_sesion.revertir, db=db, programa=programa, sesion=sesion, acuerdo=acuerdo,
                    motivo=cuerpo.motivo, actor=quien, operacion_id=_operacion(operacion_id))
