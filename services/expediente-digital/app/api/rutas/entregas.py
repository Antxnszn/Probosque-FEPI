"""Rutas de entregas de ministración y confirmación de recepción."""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencias import actor, exige, exige_identidad
from app.api.rutas.solicitudes import serializar
from app.aplicacion import entregas as casos
from app.general.adhesion import documento_contrato
from app.infraestructura.base_datos import sesion
from app.infraestructura.clientes.formalizacion import PlanPago
from app.infraestructura.modelos import Solicitud

router = APIRouter(prefix="/interno/v1", tags=["entregas"])


def pago_de(fila: Solicitud, plan: PlanPago) -> dict:
    archivo = documento_contrato(fila)
    return {
        "documento_id": archivo.id if archivo is not None else None,
        "nombre": archivo.nombre if archivo is not None else "",
        "titulo": (archivo.titulo if archivo is not None and archivo.titulo else "Contrato de adhesión"),
        "monto": f"{plan.monto:.2f}" if plan.monto is not None else None,
        "porcentaje": plan.porcentaje,
        "monto_inicial": f"{plan.inicial:.2f}" if plan.inicial is not None else None,
        "texto": plan.texto,
    }


def respuesta(fila: Solicitud, quien: dict, plan: PlanPago) -> dict:
    return {
        **serializar(fila, quien),
        "nombre_solicitante": fila.nombre_solicitante,
        "pago": pago_de(fila, plan),
    }


@router.get("/finanzas/entregas")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"administracion_finanzas"})
    return [respuesta(fila, quien, plan) for fila, plan in casos.bandeja(db, quien)]


@router.get("/finanzas/entregas/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"administracion_finanzas"})
    fila, plan = casos.detalle(db, solicitud_id, quien)
    return respuesta(fila, quien, plan)


@router.post("/finanzas/entregas/{solicitud_id}", status_code=201)
def registrar_finanzas(
    solicitud_id: int,
    fecha: str = Form(...),
    tipo: str = Form(...),
    monto: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige_identidad(quien, {"administracion_finanzas"})
    fila, plan = casos.registrar(db, solicitud_id, fecha, tipo, monto, archivo, quien)
    return respuesta(fila, quien, plan)


@router.get("/fiduciaria/entregas")
def bandeja_fiduciaria(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"fiduciaria"})
    return [respuesta(fila, quien, plan) for fila, plan in casos.bandeja(db, quien)]


@router.get("/fiduciaria/entregas/{solicitud_id}")
def detalle_fiduciaria(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"fiduciaria"})
    fila, plan = casos.detalle(db, solicitud_id, quien)
    return respuesta(fila, quien, plan)


@router.post("/fiduciaria/entregas/{solicitud_id}", status_code=201)
def registrar_fiduciaria(
    solicitud_id: int,
    fecha: str = Form(...),
    tipo: str = Form(...),
    monto: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige_identidad(quien, {"fiduciaria"})
    fila, plan = casos.registrar(db, solicitud_id, fecha, tipo, monto, archivo, quien)
    return respuesta(fila, quien, plan)


@router.post("/entregas/{entrega_id}/confirmar")
def confirmar(entrega_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    return serializar(casos.confirmar(db, entrega_id, quien), quien)
