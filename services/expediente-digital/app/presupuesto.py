from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.general.presupuesto import programa_valido, validar_movimiento
from app.persistencia.presupuesto import lectura, registrar_movimiento

router = APIRouter(prefix="/interno/v1/finanzas", tags=["presupuesto"])


class MovimientoEntrada(BaseModel):
    programa: str
    tipo: str
    monto: str
    fecha: date
    motivo: str = ""
    acuerdo: str = ""
    origen: str = ""


LECTORES = {"administracion_finanzas", "comite", "area_tecnica"}


def acceso(quien: dict) -> None:
    exige(quien, {"administracion_finanzas"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def acceso_lectura(quien: dict) -> None:
    exige(quien, LECTORES)
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


@router.get("/presupuesto")
def consultar(programa: str = "CC", db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_lectura(quien)
    return lectura(db, programa_valido(programa))


@router.post("/presupuesto", status_code=201)
def registrar(cuerpo: MovimientoEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    programa = programa_valido(cuerpo.programa)
    datos = validar_movimiento(cuerpo.tipo, cuerpo.monto, cuerpo.motivo, cuerpo.acuerdo, cuerpo.origen)
    registrar_movimiento(db, programa, cuerpo.fecha, quien["id"], **datos)
    db.commit()
    return lectura(db, programa)
