"""Reintegro cuando la visita de cierre acredita el incumplimiento."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.formalizacion import BANCOS, CARGA, _hectareas, fila_de
from app.modelos import MovimientoPresupuesto, PedidoPago, ReintegroCaso, Solicitud, VisitaSeguimiento
from app.presupuesto import pesos_enteros

router = APIRouter(prefix="/interno/v1", tags=["reintegro"])
CAUSAS = {
    "reglas": "Incumplimiento de la convocatoria, las reglas o el contrato de adhesión",
    "falsa": "Información falsa, o conflicto de propiedad, posesión o litigio",
    "desistimiento": "Desistimiento del apoyo",
    "superficie": "Actividades menores al 70 % de la superficie asignada",
}
RESULTADOS = {"cumplio", "proporcional", "incumplimiento"}


def es_incumplimiento(fila: Solicitud) -> bool:
    return any(visita.resultado == "incumplimiento" for visita in fila.visitas)


def monto_segunda(fila: Solicitud, monto: Decimal, inicial: Decimal) -> Decimal:
    visita = next((item for item in fila.visitas if item.resultado == "proporcional"), None)
    if visita is None or visita.superficie_acreditada is None:
        return (monto - inicial).quantize(Decimal("0.01"))
    asignada = _hectareas(fila)
    if asignada is None or asignada <= 0:
        return (monto - inicial).quantize(Decimal("0.01"))
    hecho = Decimal(str(visita.superficie_acreditada)) / Decimal(str(asignada))
    corresponde = (monto * hecho).quantize(Decimal("0.01"))
    resto = corresponde - inicial
    return resto if resto > 0 else Decimal("0.00")


def _estado(caso: ReintegroCaso) -> str:
    if caso.deposito_en:
        return "depositado"
    if caso.aviso_en:
        return "avisado"
    if caso.fecha_acuerdo:
        return "acordado"
    return "hallazgo"


def _porcentaje(caso: ReintegroCaso, fila: Solicitud) -> str:
    asignada = _hectareas(fila)
    if caso.superficie_acreditada is None or asignada is None or asignada <= 0:
        return ""
    return f"{(Decimal(str(caso.superficie_acreditada)) / Decimal(str(asignada)) * 100).quantize(Decimal('1'))} %"


def entra_a_bolsa(programa: str, monto: str) -> bool:
    if programa in {"RHF", "PS"} and Decimal(str(monto or "0")) <= 0:
        return False
    return Decimal(str(monto or "0")) > 0


def _medio(fila: Solicitud, monto: str) -> str:
    if fila.programa == "PSA":
        return "fideicomiso"
    if not entra_a_bolsa(fila.programa, monto):
        return "especie"
    return "economico"


def pieza(caso: ReintegroCaso, fila: Solicitud) -> dict:
    asignada = _hectareas(fila)
    return {
        "id": caso.id,
        "solicitud_id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "causa": caso.causa,
        "titulo": CAUSAS.get(caso.causa, caso.causa),
        "superficie_acreditada": caso.superficie_acreditada,
        "superficie_asignada": float(asignada) if asignada is not None else None,
        "porcentaje": _porcentaje(caso, fila),
        "monto": caso.monto,
        "medio": _medio(fila, caso.monto),
        "planta": "El costo oficial de la planta no establecida no entra a esta bolsa." if fila.programa in {"RHF", "PS"} else "",
        "acuerdo": caso.acuerdo or "",
        "fecha_acuerdo": caso.fecha_acuerdo.isoformat() if caso.fecha_acuerdo else "",
        "banco": caso.banco or "",
        "clabe": caso.clabe or "",
        "aviso": caso.aviso_en.isoformat() if caso.aviso_en else "",
        "deposito": caso.deposito_en.isoformat() if caso.deposito_en else "",
        "estado": _estado(caso),
    }


def _fecha(texto: str) -> date:
    try:
        valor = date.fromisoformat(texto)
    except ValueError:
        raise HTTPException(status_code=422, detail="La fecha no es válida") from None
    if valor > date.today():
        raise HTTPException(status_code=422, detail="La fecha no puede ser posterior a hoy")
    return valor


def _medida(texto: str) -> float:
    try:
        valor = float(str(texto).strip().replace(",", ""))
    except ValueError:
        raise HTTPException(status_code=422, detail="La superficie acreditada no es válida") from None
    if valor < 0:
        raise HTTPException(status_code=422, detail="La superficie acreditada no es válida")
    return valor


def _caso(fila: Solicitud) -> ReintegroCaso:
    if fila.reintegro is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return fila.reintegro


def _lista(db: Session) -> list[Solicitud]:
    return list(db.scalars(select(Solicitud).options(*CARGA).join(Solicitud.reintegro).order_by(Solicitud.id.desc())).unique())


def aplicar_resultado(fila: Solicitud, visita: VisitaSeguimiento, resultado: str, causa: str, superficie: str, db: Session, quien: dict) -> None:
    if resultado not in RESULTADOS:
        raise HTTPException(status_code=422, detail="El resultado de la visita es cumplió, proporcional o incumplimiento")
    if any(item.resultado for item in fila.visitas):
        raise HTTPException(status_code=409, detail="El resultado de la visita de cierre ya está registrado")
    asignada = _hectareas(fila)
    if resultado == "cumplio":
        for otra in fila.visitas:
            otra.cierre = otra.id == visita.id
            otra.resultado = "cumplio" if otra.id == visita.id else ""
        return
    if asignada is None or asignada <= 0:
        raise HTTPException(status_code=422, detail="Falta la superficie asignada")
    if resultado == "incumplimiento" and causa not in CAUSAS:
        raise HTTPException(status_code=422, detail="La causa del reintegro no corresponde a la regla")
    pide_superficie = resultado == "proporcional" or causa == "superficie"
    acreditada = _medida(superficie) if pide_superficie else None
    limite = float(asignada) * 0.7
    if resultado == "proporcional":
        if acreditada < limite or acreditada >= float(asignada):
            raise HTTPException(status_code=422, detail="La parte proporcional va del 70 % y por debajo del 100 % de la superficie asignada")
        for otra in fila.visitas:
            otra.cierre = otra.id == visita.id
            otra.resultado = ""
        visita.resultado = "proporcional"
        visita.superficie_acreditada = acreditada
        return
    if causa == "superficie" and acreditada >= limite:
        raise HTTPException(status_code=422, detail="Con el 70 % o más de la superficie asignada el resultado es la parte proporcional")
    pagos = db.scalars(select(PedidoPago).where(PedidoPago.solicitud_id == fila.id, PedidoPago.estado == "avisado")).all()
    total = sum((Decimal(pedido.monto) for pedido in pagos), Decimal("0"))
    if total <= 0 and fila.programa not in {"RHF", "PS"}:
        raise HTTPException(status_code=422, detail="No hay una ministración avisada para reintegrar")
    for otra in fila.visitas:
        otra.cierre = False
        otra.resultado = ""
    visita.resultado = "incumplimiento"
    visita.cierre = False
    visita.superficie_acreditada = acreditada
    db.add(ReintegroCaso(
        solicitud_id=fila.id,
        visita_id=visita.id,
        causa=causa,
        superficie_acreditada=acreditada,
        monto=f"{total.quantize(Decimal('0.01'))}",
        usuario_id=quien["id"],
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
    if fila.programa == "PSA":
        exige(quien, {"fiduciaria"})
        return
    exige(quien, {"administracion_finanzas"})


def _de_dinero(fila: Solicitud, quien: dict) -> bool:
    if fila.reintegro is None or fila.reintegro.fecha_acuerdo is None:
        return False
    if fila.programa == "PSA":
        return quien.get("puesto") == "fiduciaria"
    return quien.get("puesto") == "administracion_finanzas"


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
    if fila.programa == "PSA":
        motivo = f"Reintegro a la cuenta del fideicomiso. {motivo}"
    db.add(MovimientoPresupuesto(
        programa=fila.programa,
        tipo="reintegro",
        monto=monto,
        fecha=caso.deposito_en,
        motivo=motivo,
        acuerdo=caso.acuerdo,
        usuario_id=quien["id"],
    ))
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
