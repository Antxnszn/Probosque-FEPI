"""Reintegro cuando la visita de cierre acredita el incumplimiento."""

from fastapi import APIRouter, Depends, Form
from sqlalchemy.orm import Session

from app.api.dependencias import actor, exige
from app.aplicacion import reintegro as casos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["reintegro"])


@router.get("/comite/reintegros")
def bandeja_comite(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"comite"})
    return casos.bandeja_comite(db)


@router.get("/comite/reintegros/{solicitud_id}")
def detalle_comite(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"comite"})
    return casos.detalle_comite(db, solicitud_id)


@router.post("/comite/reintegros/{solicitud_id}/acuerdo")
def guardar_acuerdo(
    solicitud_id: int,
    acuerdo: str = Form(...),
    fecha: str = Form(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"comite"})
    return casos.registrar_acuerdo(db, solicitud_id, acuerdo, fecha, quien["id"])


@router.get("/finanzas/reintegros")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"administracion_finanzas", "fiduciaria"})
    return casos.bandeja_finanzas(db, quien)


@router.get("/finanzas/reintegros/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"administracion_finanzas", "fiduciaria"})
    return casos.detalle_finanzas(db, solicitud_id, quien)


@router.post("/finanzas/reintegros/{solicitud_id}/cuenta")
def guardar_cuenta(
    solicitud_id: int,
    banco: str = Form(...),
    clabe: str = Form(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return casos.registrar_cuenta(db, solicitud_id, banco, clabe, quien)


@router.post("/finanzas/reintegros/{solicitud_id}/deposito")
def guardar_deposito(
    solicitud_id: int,
    ejercicio: int | None = Form(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return casos.registrar_deposito(db, solicitud_id, quien, ejercicio)


@router.get("/juridica/reintegros")
def bandeja_juridica(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"unidad_juridica"})
    return casos.bandeja_juridica(db)


@router.get("/juridica/reintegros/{solicitud_id}")
def detalle_juridica(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"unidad_juridica"})
    return casos.detalle_juridica(db, solicitud_id)
