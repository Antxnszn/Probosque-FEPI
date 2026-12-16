"""Casos de uso del libro presupuestal consultado por Finanzas.

Coordinan la validación del dominio con la única puerta de escritura del libro.
La transacción se confirma aquí y el adaptador HTTP solo traduce la petición.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.general.presupuesto import programa_valido, validar_movimiento
from app.infraestructura.persistencia.presupuesto import lectura, registrar_movimiento


def consultar(db: Session, programa: str) -> dict:
    return lectura(db, programa_valido(programa))


def registrar(
    db: Session,
    *,
    programa: str,
    tipo: str,
    monto: str,
    fecha: date,
    motivo: str,
    acuerdo: str,
    origen: str,
    usuario_id: int,
) -> dict:
    programa = programa_valido(programa)
    datos = validar_movimiento(tipo, monto, motivo, acuerdo, origen)
    registrar_movimiento(db, programa, fecha, usuario_id, **datos)
    db.commit()
    return lectura(db, programa)
