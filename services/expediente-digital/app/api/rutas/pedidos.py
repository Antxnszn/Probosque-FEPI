"""Rutas de los pedidos de pago.

Solo comprueban el puesto y delegan los casos de uso.
"""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencias import acceso_pedidos, actor
from app.aplicacion import pedidos as casos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["pedidos"])


@router.get("/delegacion/pedidos")
def bandeja_delegacion(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "delegacion")
    return casos.bandeja("delegacion", db, quien)


@router.get("/delegacion/pedidos/{solicitud_id}")
def detalle_delegacion(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "delegacion")
    return casos.detalle("delegacion", solicitud_id, orden, db, quien)


@router.post("/delegacion/pedidos/{solicitud_id}", status_code=201)
def oficio_delegacion(
    solicitud_id: int,
    orden: str = Form(...),
    medio: str = Form(""),
    emisor: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_pedidos(quien, "delegacion")
    return casos.enviar_oficio(solicitud_id, orden, medio, emisor, db, quien)


@router.get("/tecnica/pedidos")
def bandeja_tecnica(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "area_tecnica")
    return casos.bandeja("area_tecnica", db, quien)


@router.get("/tecnica/pedidos/{solicitud_id}")
def detalle_tecnica(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "area_tecnica")
    return casos.detalle("area_tecnica", solicitud_id, orden, db, quien)


@router.post("/tecnica/pedidos/{solicitud_id}/turnar")
def turnar_tecnica(solicitud_id: int, orden: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "area_tecnica")
    return casos.turnar(solicitud_id, orden, db, quien)


@router.get("/finanzas/pedidos")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "administracion_finanzas")
    return casos.bandeja("administracion_finanzas", db, quien)


@router.get("/finanzas/pedidos/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "administracion_finanzas")
    return casos.detalle("administracion_finanzas", solicitud_id, orden, db, quien)


@router.post("/finanzas/pedidos/{solicitud_id}")
def aviso_finanzas(
    solicitud_id: int,
    orden: str = Form(...),
    fecha: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_pedidos(quien, "administracion_finanzas")
    return casos.avisar("administracion_finanzas", solicitud_id, orden, fecha, archivo, db, quien)


@router.get("/fiduciaria/pedidos")
def bandeja_fiduciaria(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "fiduciaria")
    return casos.bandeja("fiduciaria", db, quien)


@router.get("/fiduciaria/pedidos/{solicitud_id}")
def detalle_fiduciaria(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_pedidos(quien, "fiduciaria")
    return casos.detalle("fiduciaria", solicitud_id, orden, db, quien)


@router.post("/fiduciaria/pedidos/{solicitud_id}")
def aviso_fiduciaria(
    solicitud_id: int,
    orden: str = Form(...),
    fecha: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_pedidos(quien, "fiduciaria")
    return casos.avisar("fiduciaria", solicitud_id, orden, fecha, archivo, db, quien)
