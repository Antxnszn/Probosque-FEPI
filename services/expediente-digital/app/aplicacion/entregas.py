"""Casos de uso de las entregas y de la confirmación de recepción."""

import re
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.general.acceso import puede_entregar
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.infraestructura.clientes.formalizacion import PlanPago, planes_de_pago
from app.infraestructura.documentos.archivos import ArchivoSubido, leer_pdf
from app.infraestructura.modelos import EntregaAviso, Solicitud
from app.infraestructura.persistencia.documentos import guardar_archivo
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.presupuesto import marcas_publicadas
from app.infraestructura.persistencia.solicitudes import CARGA, fila_de, marcar


def _filas(db: Session) -> list[Solicitud]:
    return list(db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all())


def bandeja(db: Session, quien: dict) -> list[tuple[Solicitud, PlanPago]]:
    visibles = [fila for fila in _filas(db) if puede_entregar(fila, quien)]
    planes = planes_de_pago(visibles, marcas_publicadas(db))
    return [(fila, planes[fila.id]) for fila in visibles]


def detalle(db: Session, solicitud_id: int, quien: dict) -> tuple[Solicitud, PlanPago]:
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_entregar(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    return fila, planes_de_pago([fila], marcas_publicadas(db))[fila.id]


def registrar(
    db: Session,
    solicitud_id: int,
    fecha_texto: str,
    tipo: str,
    monto: str,
    archivo: ArchivoSubido | None,
    quien: dict,
) -> tuple[Solicitud, PlanPago]:
    try:
        dia = date.fromisoformat(fecha_texto)
    except ValueError as exc:
        raise DatoInvalido("La fecha de la entrega no es válida") from exc
    tipo_limpio = tipo.strip()
    monto_limpio = monto.strip().replace("$", "").replace(",", "").replace(" ", "")
    if not tipo_limpio or len(tipo_limpio) > 120:
        raise DatoInvalido("Escribe el concepto")
    if not re.fullmatch(r"\d{1,12}(\.\d{1,2})?", monto_limpio):
        raise DatoInvalido("El monto debe ser un número")
    cantidad = Decimal(monto_limpio)
    if cantidad <= 0:
        raise DatoInvalido("El monto debe ser un número")
    monto_limpio = f"{cantidad:.2f}"
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise DatoInvalido("La evidencia debe ser un PDF válido")
    fila = db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not puede_entregar(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    plan = planes_de_pago([fila], marcas_publicadas(db))[fila.id]
    documento = guardar_archivo(
        solicitud_id, pdf[0], pdf[1], "comprobante_entrega", "Comprobante de entrega", quien["id"], db
    )
    db.add(
        EntregaAviso(
            solicitud_id=solicitud_id,
            fecha=dia,
            tipo=tipo_limpio,
            monto=monto_limpio,
            documento_id=documento.id,
            confirmada=False,
            usuario_id=quien["id"],
        )
    )
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "entregas"])
    fila = fila_de(db, solicitud_id)
    uniformar_nombres(fila)
    db.commit()
    return fila, plan


def confirmar(db: Session, entrega_id: int, quien: dict) -> Solicitud:
    aviso = db.get(EntregaAviso, entrega_id)
    if aviso is None:
        raise NoEncontrado("El aviso no existe")
    fila = fila_de(db, aviso.solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise NoEncontrado("El aviso no existe")
    if aviso.confirmada:
        raise Conflicto("La recepción ya quedó confirmada")
    aviso.confirmada = True
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["entregas"])
    fila = fila_de(db, fila.id)
    db.commit()
    return fila
