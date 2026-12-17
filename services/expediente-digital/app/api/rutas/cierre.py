"""Rutas del cierre, el pase a gestión documental y las quejas.

Solo convierten HTTP y delegan los casos de uso.
"""

from fastapi import APIRouter, Depends, Form
from sqlalchemy.orm import Session

from app.api.dependencias import acceso_archivo, acceso_seguimiento, actor, exige
from app.api.rutas.solicitudes import serializar
from app.aplicacion import cierre as casos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["cierre"])


@router.get("/seguimiento/archivo")
def bandeja_pase(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    return casos.bandeja_pase(db)


@router.get("/seguimiento/archivo/{solicitud_id}")
def detalle_pase(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    return casos.detalle_pase(db, solicitud_id)


@router.post("/seguimiento/archivo/{solicitud_id}")
def pasar_archivo(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    return casos.pasar_archivo(db, solicitud_id, quien)


@router.post("/seguimiento/solicitudes/{solicitud_id}/cierre")
def registrar_cierre(solicitud_id: int, tipo: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila, pieza = casos.registrar_cierre(db, solicitud_id, tipo, quien)
    return {
        **serializar(fila, quien),
        "nombre_solicitante": pieza["nombre_solicitante"],
        "cierre": pieza["cierre"],
    }


@router.get("/archivo/solicitudes")
def bandeja_archivo(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_archivo(quien)
    return casos.bandeja_archivo(db)


@router.get("/archivo/solicitudes/{solicitud_id}")
def detalle_archivo(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_archivo(quien)
    return casos.detalle_archivo(db, solicitud_id)


@router.get("/indicadores")
def indicadores(
    convocatoria_id: int | None = None,
    activas: str = "",
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"uippe"})
    return casos.indicadores(db, convocatoria_id, activas)


@router.get("/ejercicios")
def ejercicios(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    from app.aplicacion.preparar_uippe import resumen_ejercicios

    exige(quien, {"uippe"})
    return resumen_ejercicios(db)


@router.post("/indicadores/llevar")
def llevar_indicadores(
    convocatoria_id: int | None = None,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    from app.aplicacion.preparar_uippe import llevar

    exige(quien, {"uippe"})
    return llevar(db, quien, convocatoria_id)


@router.post("/quejas")
def presentar_queja(
    solicitud_id: int = Form(...),
    texto: str = Form(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"solicitante"})
    return casos.presentar_queja(db, solicitud_id, texto, quien)


@router.get("/quejas")
def listar_quejas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return casos.listar_quejas(db, quien)


@router.post("/quejas/{queja_id}/respuesta")
def responder_queja(
    queja_id: int,
    respuesta: str = Form(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"organo_control"})
    return casos.responder_queja(db, queja_id, respuesta, quien)
