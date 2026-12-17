"""Rutas de la visita de seguimiento de la delegación."""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencias import acceso_delegacion, actor, exige
from app.api.rutas.solicitudes import serializar
from app.aplicacion import seguimiento as casos
from app.aplicacion.formalizacion import resumen_periodo
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["seguimiento"])


def _respuesta(fila, quien: dict) -> dict:
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.get("/delegacion/seguimiento")
def bandeja(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_delegacion(quien)
    return [resumen_periodo(fila) for fila in casos.bandeja(db, quien)]


@router.get("/delegacion/seguimiento/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_delegacion(quien)
    return _respuesta(casos.detalle(db, solicitud_id, quien), quien)


@router.post("/delegacion/seguimiento/{solicitud_id}/visitas", status_code=201)
def guardar_visita(
    solicitud_id: int,
    fecha: str = Form(...),
    archivo: UploadFile | None = File(None),
    medicion: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_delegacion(quien)
    return _respuesta(casos.guardar_visita(db, solicitud_id, fecha, archivo, medicion, quien), quien)


@router.post("/delegacion/seguimiento/{solicitud_id}/visitas/{visita_id}")
def marcar_visita(
    solicitud_id: int,
    visita_id: int,
    cierre: str = Form(""),
    resultado: str = Form(""),
    causa: str = Form(""),
    superficie: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_delegacion(quien)
    fila = casos.marcar_visita(db, solicitud_id, visita_id, cierre, resultado, causa, superficie, quien)
    return _respuesta(fila, quien)


@router.post("/delegacion/seguimiento/{solicitud_id}/archivo")
def guardar_formato(
    solicitud_id: int,
    clave: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_delegacion(quien)
    return _respuesta(casos.guardar_formato(db, solicitud_id, clave, archivo, quien), quien)


@router.post("/solicitudes/{solicitud_id}/aviso")
def guardar_aviso(solicitud_id: int, fecha: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    return _respuesta(casos.guardar_aviso(db, solicitud_id, fecha, quien), quien)
