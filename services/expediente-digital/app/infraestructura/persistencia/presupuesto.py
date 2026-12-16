"""Único punto de escritura del libro. El caso de uso externo confirma la transacción."""

from datetime import date

from sqlalchemy import func, null, select, text
from sqlalchemy.orm import Session

from app.general.presupuesto import disponibilidad, incremento_lista, resumen, validar_saldo
from app.infraestructura.modelos import MovimientoPresupuesto
from app.programas.presupuesto import PARTIDAS_2026, partida_de


def bloquear_partida(db: Session, programa: str) -> None:
    partida_de(programa)
    if db.get_bind().dialect.name == "postgresql":
        # Una partida puede no tener aún filas que bloquear. Se libera con la transacción.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"),
                   {"clave": f"fepi:presupuesto:{programa}"})


def _movimientos(db: Session) -> list[MovimientoPresupuesto]:
    consulta = select(MovimientoPresupuesto).order_by(MovimientoPresupuesto.fecha, MovimientoPresupuesto.id)
    return list(db.scalars(consulta))


def saldos_disponibles(db: Session) -> dict[str, int]:
    return disponibilidad(_movimientos(db))


def lectura(db: Session, programa: str) -> dict:
    return resumen(programa, _movimientos(db))


def marcas_publicadas(db: Session) -> dict[str, dict]:
    ultimas = (
        select(func.max(MovimientoPresupuesto.id))
        .where(MovimientoPresupuesto.tipo == "lista_publicada")
        .group_by(MovimientoPresupuesto.programa)
    )
    marcas = {clave: {} for clave in PARTIDAS_2026}
    for mov in db.scalars(select(MovimientoPresupuesto).where(MovimientoPresupuesto.id.in_(ultimas))):
        if mov.programa in marcas:
            marcas[mov.programa] = dict((mov.detalle or {}).get("solicitudes") or {})
    return marcas


def registrar_movimiento(db: Session, programa: str, fecha: date, usuario_id: int, *, tipo: str,
                         monto: int, motivo: str, acuerdo: str = "", origen: str = "",
                         sesion: str = "", detalle: dict | None = None) -> None:
    bloquear_partida(db, programa)
    if tipo in {"bolsa_asignada", "adecuacion"}:
        consulta = (select(MovimientoPresupuesto)
                    .where(MovimientoPresupuesto.programa == programa)
                    .order_by(MovimientoPresupuesto.fecha, MovimientoPresupuesto.id))
        validar_saldo(programa, list(db.scalars(consulta)), tipo, monto)
    _escribir(db, programa, fecha, usuario_id, tipo=tipo, monto=monto, motivo=motivo, acuerdo=acuerdo,
              origen=origen, sesion=sesion, detalle=detalle)


def _escribir(db: Session, programa: str, fecha: date, usuario_id: int, *, tipo: str, monto: int, motivo: str,
              acuerdo: str = "", origen: str = "", sesion: str = "", detalle: dict | None = None) -> None:
    db.add(MovimientoPresupuesto(
        programa=programa, fecha=fecha, usuario_id=usuario_id, tipo=tipo, monto=monto,
        motivo=motivo, acuerdo=acuerdo, origen=origen, sesion=sesion, detalle=detalle if detalle is not None else null(),
    ))
    db.flush()


def anotar_lista_publicada(db: Session, programa: str, beneficiarios: list[tuple[int, str | None]],
                           sesion: str, acuerdo: str, fecha: date, usuario_id: int) -> None:
    bloquear_partida(db, programa)
    previa = {str(k): int(v) for k, v in marcas_publicadas(db)[programa].items()}
    delta, marca = incremento_lista(previa, beneficiarios)
    if delta > 0:
        _escribir(
            db, programa, fecha, usuario_id, tipo="lista_publicada", monto=delta,
            motivo="La resta la deja la publicación.", acuerdo=acuerdo[:120], sesion=sesion[:120],
            detalle={"solicitudes": marca},
        )
