"""Reintegro cuando la visita de cierre acredita el incumplimiento."""

from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.persistencia.solicitudes import CARGA, fila_de
from app.general.periodo import BANCOS
from app.general.reintegro import CAUSAS, entra_a_bolsa, pieza
from app.integraciones.formalizacion import evaluar_visita
from app.programas.periodo import periodo_de
from app.modelos import ReintegroCaso, Solicitud, VisitaSeguimiento
from app.general.presupuesto import pesos_enteros
from app.persistencia.presupuesto import registrar_movimiento

router = APIRouter(prefix="/interno/v1", tags=["reintegro"])


def _fecha(texto: str) -> date:
    try:
        valor = date.fromisoformat(texto)
    except ValueError:
        raise HTTPException(status_code=422, detail="La fecha no es válida") from None
    if valor > date.today():
        raise HTTPException(status_code=422, detail="La fecha no puede ser posterior a hoy")
    return valor


def _caso(fila: Solicitud) -> ReintegroCaso:
    if fila.reintegro is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return fila.reintegro


def _lista(db: Session) -> list[Solicitud]:
    return list(db.scalars(select(Solicitud).options(*CARGA).join(Solicitud.reintegro).order_by(Solicitud.id.desc())).unique())


def aplicar_resultado(fila: Solicitud, visita: VisitaSeguimiento, resultado: str, causa: str, superficie: str, db: Session, quien: dict) -> None:
    decision = evaluar_visita(fila, resultado, causa, superficie)
    for otra in fila.visitas:
        otra.cierre = otra.id == visita.id and decision.resultado != "incumplimiento"
        otra.resultado = decision.resultado if otra.id == visita.id else ""
    if decision.resultado != "cumplio":
        visita.superficie_acreditada = decision.acreditada
    if decision.reintegro is not None:
        db.add(ReintegroCaso(
            solicitud_id=fila.id, visita_id=visita.id, causa=causa,
            superficie_acreditada=decision.acreditada, monto=f"{decision.reintegro:.2f}", usuario_id=quien["id"],
        ))


@router.get("/comite/reintegros")
def bandeja_comite(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"comite"})
    return [pieza(fila.reintegro, fila) for fila in _lista(db)]


@router.get("/comite/reintegros/{solicitud_id}")
def detalle_comite(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"comite"})
    fila = fila_de(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return pieza(_caso(fila), fila)


@router.post("/comite/reintegros/{solicitud_id}/acuerdo")
def guardar_acuerdo(solicitud_id: int, acuerdo: str = Form(...), fecha: str = Form(...),
                    db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"comite"})
    fila = fila_de(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    caso = _caso(fila)
    if caso.fecha_acuerdo:
        raise HTTPException(status_code=409, detail="El acuerdo ya está registrado")
    texto = " ".join(acuerdo.split())
    if not texto or len(texto) > 120:
        raise HTTPException(status_code=422, detail="El número de acuerdo no es válido")
    caso.acuerdo = texto
    caso.fecha_acuerdo = _fecha(fecha)
    caso.acuerdo_usuario_id = quien["id"]
    db.commit()
    return pieza(caso, fila)


def _puesto_dinero(fila: Solicitud, quien: dict) -> None:
    exige(quien, {periodo_de(fila.programa).puesto_pago})


def _de_dinero(fila: Solicitud, quien: dict) -> bool:
    if fila.reintegro is None or fila.reintegro.fecha_acuerdo is None:
        return False
    return quien.get("puesto") == periodo_de(fila.programa).puesto_pago


@router.get("/finanzas/reintegros")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"administracion_finanzas", "fiduciaria"})
    return [pieza(fila.reintegro, fila) for fila in _lista(db) if _de_dinero(fila, quien)]


@router.get("/finanzas/reintegros/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"administracion_finanzas", "fiduciaria"})
    fila = fila_de(db, solicitud_id)
    if fila is None or not _de_dinero(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return pieza(_caso(fila), fila)


@router.post("/finanzas/reintegros/{solicitud_id}/cuenta")
def guardar_cuenta(solicitud_id: int, banco: str = Form(...), clabe: str = Form(...),
                   db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = fila_de(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    _puesto_dinero(fila, quien)
    caso = _caso(fila)
    if caso.fecha_acuerdo is None:
        raise HTTPException(status_code=422, detail="El acuerdo de la instancia normativa todavía no está")
    if caso.aviso_en:
        raise HTTPException(status_code=409, detail="El aviso de reintegro ya está registrado")
    if banco not in BANCOS:
        raise HTTPException(status_code=422, detail="El banco no está en la lista")
    digitos = "".join(caracter for caracter in clabe if caracter.isdigit())
    if len(digitos) != 18:
        raise HTTPException(status_code=422, detail="La CLABE tiene 18 dígitos")
    caso.banco = banco
    caso.clabe = digitos
    caso.aviso_en = date.today()
    caso.aviso_usuario_id = quien["id"]
    db.commit()
    return pieza(caso, fila)


@router.post("/finanzas/reintegros/{solicitud_id}/deposito")
def guardar_deposito(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update())
    fila = fila_de(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    _puesto_dinero(fila, quien)
    caso = _caso(fila)
    if caso.aviso_en is None:
        raise HTTPException(status_code=422, detail="El aviso de reintegro todavía no está")
    if caso.deposito_en:
        raise HTTPException(status_code=409, detail="El depósito ya está registrado")
    if not entra_a_bolsa(fila.programa, caso.monto):
        raise HTTPException(status_code=422, detail="El reintegro en especie no se suma a la bolsa de dinero")
    monto = pesos_enteros(caso.monto)
    caso.deposito_en = date.today()
    caso.deposito_usuario_id = quien["id"]
    motivo = f"Reintegro de {fila.folio or fila.nombre_solicitante}. {CAUSAS.get(caso.causa, caso.causa)}"
    if periodo_de(fila.programa).fiduciaria:
        motivo = f"Reintegro a la cuenta del fideicomiso. {motivo}"
    registrar_movimiento(db, fila.programa, caso.deposito_en, quien["id"], tipo="reintegro",
                         monto=monto, motivo=motivo, acuerdo=caso.acuerdo)
    db.commit()
    return pieza(caso, fila)


@router.get("/juridica/reintegros")
def bandeja_juridica(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"unidad_juridica"})
    return [pieza(fila.reintegro, fila) for fila in _lista(db) if fila.reintegro.aviso_en and fila.reintegro.deposito_en is None]


@router.get("/juridica/reintegros/{solicitud_id}")
def detalle_juridica(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"unidad_juridica"})
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.reintegro is None or fila.reintegro.aviso_en is None or fila.reintegro.deposito_en is not None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return pieza(fila.reintegro, fila)
