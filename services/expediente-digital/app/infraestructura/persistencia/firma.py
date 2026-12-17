"""Clave única de quien solicita. Se crea una vez y se reutiliza en todo el trámite."""

import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infraestructura.modelos import FirmaSolicitante


def firma_de(db: Session, cuenta_id: int) -> str:
    fila = db.get(FirmaSolicitante, cuenta_id)
    if fila is not None:
        return fila.codigo
    for _ in range(5):
        grupos = secrets.token_hex(8).upper()
        codigo = "FEPI-" + "-".join(grupos[indice:indice + 4] for indice in range(0, 16, 4))
        if db.scalar(select(FirmaSolicitante.cuenta_id).where(FirmaSolicitante.codigo == codigo)):
            continue
        try:
            with db.begin_nested():
                db.add(FirmaSolicitante(cuenta_id=cuenta_id, codigo=codigo))
            return codigo
        except IntegrityError:
            continue
    raise RuntimeError("No se pudo crear la firma del solicitante")
