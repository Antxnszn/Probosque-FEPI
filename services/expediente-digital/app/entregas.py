import re
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.formalizacion import CARGA, fila_de, guardar_archivo, leer_pdf
from app.modelos import EntregaAviso, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import es_navidad, marcar, serializar

router = APIRouter(prefix="/interno/v1", tags=["entregas"])


def acceso(quien: dict, puesto: str) -> None:
    exige(quien, {puesto})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def corresponde(fila: Solicitud, quien: dict) -> bool:
    if fila.contrato is None or not fila.contrato.formalizado:
        return False
    if quien["puesto"] == "fiduciaria":
        return fila.programa == "PSA"
    if quien["puesto"] == "administracion_finanzas":
        return fila.programa != "PSA" and not es_navidad(fila)
    return False


def respuesta(fila: Solicitud, quien: dict) -> dict:
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


def bandeja(puesto: str, db: Session, quien: dict) -> list[dict]:
    acceso(quien, puesto)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return [respuesta(fila, quien) for fila in filas if corresponde(fila, quien)]


def detalle(puesto: str, solicitud_id: int, db: Session, quien: dict) -> dict:
    acceso(quien, puesto)
    fila = fila_de(db, solicitud_id)
    if fila is None or not corresponde(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return respuesta(fila, quien)


def registrar(puesto: str, solicitud_id: int, fecha_texto: str, tipo: str, monto: str, archivo: UploadFile | None, db: Session, quien: dict) -> dict:
    acceso(quien, puesto)
    try:
        dia = date.fromisoformat(fecha_texto)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="La fecha de la entrega no es válida") from exc
    tipo_limpio = tipo.strip()
    monto_limpio = monto.strip().replace("$", "").replace(",", "").replace(" ", "")
    if not tipo_limpio or len(tipo_limpio) > 120:
        raise HTTPException(status_code=422, detail="Escribe el concepto")
    if not re.fullmatch(r"\d{1,12}(\.\d{1,2})?", monto_limpio):
        raise HTTPException(status_code=422, detail="El monto debe ser un número")
    cantidad = Decimal(monto_limpio)
    if cantidad <= 0:
        raise HTTPException(status_code=422, detail="El monto debe ser un número")
    monto_limpio = f"{cantidad:.2f}"
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    fila = db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not corresponde(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    documento = guardar_archivo(solicitud_id, pdf[0], pdf[1], "comprobante_entrega", "Comprobante de entrega", quien["id"], db)
    db.add(EntregaAviso(solicitud_id=solicitud_id, fecha=dia, tipo=tipo_limpio, monto=monto_limpio, documento_id=documento.id, confirmada=False, usuario_id=quien["id"]))
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "entregas"])
    fila = fila_de(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = respuesta(fila, quien)
    db.commit()
    return cuerpo


@router.get("/finanzas/entregas")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("administracion_finanzas", db, quien)


@router.get("/finanzas/entregas/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("administracion_finanzas", solicitud_id, db, quien)


@router.post("/finanzas/entregas/{solicitud_id}", status_code=201)
def registrar_finanzas(solicitud_id: int, fecha: str = Form(...), tipo: str = Form(...), monto: str = Form(...),
                       archivo: UploadFile | None = File(None), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return registrar("administracion_finanzas", solicitud_id, fecha, tipo, monto, archivo, db, quien)


@router.get("/fiduciaria/entregas")
def bandeja_fiduciaria(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("fiduciaria", db, quien)


@router.get("/fiduciaria/entregas/{solicitud_id}")
def detalle_fiduciaria(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("fiduciaria", solicitud_id, db, quien)


@router.post("/fiduciaria/entregas/{solicitud_id}", status_code=201)
def registrar_fiduciaria(solicitud_id: int, fecha: str = Form(...), tipo: str = Form(...), monto: str = Form(...),
                         archivo: UploadFile | None = File(None), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return registrar("fiduciaria", solicitud_id, fecha, tipo, monto, archivo, db, quien)


@router.post("/entregas/{entrega_id}/confirmar")
def confirmar(entrega_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    aviso = db.get(EntregaAviso, entrega_id)
    if aviso is None:
        raise HTTPException(status_code=404, detail="El aviso no existe")
    fila = fila_de(db, aviso.solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise HTTPException(status_code=404, detail="El aviso no existe")
    if aviso.confirmada:
        raise HTTPException(status_code=409, detail="La recepción ya quedó confirmada")
    aviso.confirmada = True
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["entregas"])
    fila = fila_de(db, fila.id)
    cuerpo = serializar(fila, quien)
    db.commit()
    return cuerpo
