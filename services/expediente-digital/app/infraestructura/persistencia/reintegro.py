"""Consultas del agregado de reintegro."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infraestructura.modelos import Solicitud
from app.infraestructura.persistencia.solicitudes import CARGA


def con_reintegro(db: Session) -> list[Solicitud]:
    consulta = (
        select(Solicitud)
        .options(*CARGA)
        .join(Solicitud.reintegro)
        .order_by(Solicitud.id.desc())
    )
    return list(db.scalars(consulta).unique())
