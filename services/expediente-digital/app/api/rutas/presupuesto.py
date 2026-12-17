from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencias import actor, exige
from app.aplicacion import presupuesto as casos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1/finanzas", tags=["presupuesto"])


class MovimientoEntrada(BaseModel):
    programa: str
    tipo: str
    monto: str
    fecha: date
    motivo: str = ""
    acuerdo: str = ""
    origen: str = ""
    ejercicio: int | None = None
    fuente: str = ""
    operacion_id: str = ""


class LiberacionEntrada(BaseModel):
    programa: str
    ejercicio: int
    solicitudes: list[int]
    motivo: str
    acuerdo: str
    sesion: str = ""
    fecha: date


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
def consultar(programa: str = "CC", ejercicio: int | None = None, db: Session = Depends(sesion),
              quien: dict = Depends(actor)):
    acceso_lectura(quien)
    return casos.consultar(db, programa, ejercicio)


@router.get("/presupuesto/conciliacion")
def conciliacion(programa: str | None = None, ejercicio: int | None = None, db: Session = Depends(sesion),
                 quien: dict = Depends(actor)):
    acceso_lectura(quien)
    return casos.conciliacion(db, programa, ejercicio)


@router.post("/presupuesto", status_code=201)
def registrar(cuerpo: MovimientoEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    return casos.registrar(
        db,
        programa=cuerpo.programa,
        tipo=cuerpo.tipo,
        monto=cuerpo.monto,
        fecha=cuerpo.fecha,
        motivo=cuerpo.motivo,
        acuerdo=cuerpo.acuerdo,
        origen=cuerpo.origen,
        usuario_id=quien["id"],
        ejercicio=cuerpo.ejercicio,
        fuente=cuerpo.fuente,
        operacion_id=cuerpo.operacion_id,
    )


@router.post("/presupuesto/liberacion", status_code=201)
def liberar(cuerpo: LiberacionEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    return casos.liberar(
        db,
        programa=cuerpo.programa,
        ejercicio=cuerpo.ejercicio,
        solicitudes=cuerpo.solicitudes,
        motivo=cuerpo.motivo,
        acuerdo=cuerpo.acuerdo,
        sesion=cuerpo.sesion,
        fecha=cuerpo.fecha,
        usuario_id=quien["id"],
    )
