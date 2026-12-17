"""Casos de uso del libro presupuestal consultado por Finanzas.

Coordinan la validación del dominio con la única puerta de escritura del libro.
La transacción se confirma aquí y el adaptador HTTP solo traduce la petición.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.general.errores import DatoInvalido
from app.general.presupuesto import (
    fuente_valida,
    programa_valido,
    validar_ejercicio,
    validar_movimiento,
)
from app.infraestructura.persistencia.presupuesto import (
    conciliar,
    lectura,
    liberar_lista,
    registrar_movimiento,
)


def consultar(db: Session, programa: str, ejercicio: int | None = None) -> dict:
    programa = programa_valido(programa)
    return lectura(db, programa, validar_ejercicio(ejercicio) if ejercicio is not None else None)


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
    ejercicio: int | None = None,
    fuente: str = "",
    operacion_id: str = "",
) -> dict:
    programa = programa_valido(programa)
    datos = validar_movimiento(tipo, monto, motivo, acuerdo, origen)
    # El ejercicio se pide explícito. Por compatibilidad se toma el año de la
    # fecha de la operación que envía el cliente, nunca el reloj del servidor.
    ejercicio = validar_ejercicio(ejercicio if ejercicio is not None else fecha.year)
    registrar_movimiento(
        db, programa, fecha, usuario_id, ejercicio=ejercicio,
        fuente=fuente_valida(programa, datos["tipo"], datos["origen"], fuente),
        operacion_id=operacion_id.strip(), **datos,
    )
    db.commit()
    return lectura(db, programa, ejercicio)


def liberar(
    db: Session,
    *,
    programa: str,
    ejercicio: int,
    solicitudes: list[int],
    motivo: str,
    acuerdo: str,
    sesion: str,
    fecha: date,
    usuario_id: int,
) -> dict:
    programa = programa_valido(programa)
    ejercicio = validar_ejercicio(ejercicio)
    if not solicitudes:
        raise DatoInvalido("La liberación indica al menos una solicitud")
    if not " ".join(motivo.split()) or not " ".join(acuerdo.split()):
        raise DatoInvalido("La liberación lleva motivo y acuerdo del comité")
    resultado = liberar_lista(
        db, programa, ejercicio, solicitudes, motivo=" ".join(motivo.split())[:500],
        acuerdo=" ".join(acuerdo.split()), sesion=" ".join(sesion.split()),
        fecha=fecha, usuario_id=usuario_id,
    )
    db.commit()
    return resultado


def conciliacion(db: Session, programa: str | None = None, ejercicio: int | None = None) -> dict:
    limpio = programa_valido(programa) if programa else None
    return conciliar(db, limpio, validar_ejercicio(ejercicio) if ejercicio is not None else None)
