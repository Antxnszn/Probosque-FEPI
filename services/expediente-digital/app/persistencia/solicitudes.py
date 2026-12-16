"""Consultas compartidas y relaciones del agregado, sin comprobaciones de rol."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modelos import ContratoExpediente, Solicitud

CARGA_SOLICITUD = (
    selectinload(Solicitud.personas),
    selectinload(Solicitud.documentos),
    selectinload(Solicitud.refrendos),
    selectinload(Solicitud.resolucion),
    selectinload(Solicitud.contrato).selectinload(ContratoExpediente.compromisos),
    selectinload(Solicitud.entregas),
    selectinload(Solicitud.quejas),
)
CARGA = (
    *CARGA_SOLICITUD,
    selectinload(Solicitud.visitas),
    selectinload(Solicitud.reintegro),
    selectinload(Solicitud.pedidos),
)


def fila_de(db: Session, solicitud_id: int, *, bloquear: bool = False) -> Solicitud | None:
    consulta = select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def carga(db: Session, solicitud_id: int, *, bloquear: bool = False) -> Solicitud | None:
    consulta = select(Solicitud).options(*CARGA_SOLICITUD).where(Solicitud.id == solicitud_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def expedientes(db: Session) -> list[Solicitud]:
    return list(db.scalars(select(Solicitud).options(*CARGA_SOLICITUD).order_by(Solicitud.id.desc())))
