"""Único punto de escritura del libro. El caso de uso externo confirma la transacción."""

from datetime import date

from sqlalchemy import func, null, select, text
from sqlalchemy.orm import Session

from app.general.errores import Conflicto, DatoInvalido
from app.general.presupuesto import (
    disponibilidad,
    incremento_lista,
    resumen,
    validar_saldo,
)
from app.infraestructura.modelos import MovimientoPresupuesto
from app.programas.presupuesto import PARTIDAS_2026, partida_de

MARCAS = ("lista_publicada", "lista_liberada")


def bloquear_partida(db: Session, programa: str, ejercicio: int | None = None) -> None:
    partida_de(programa)
    if db.get_bind().dialect.name == "postgresql":
        # Una partida puede no tener aún filas que bloquear. Se libera con la transacción.
        clave = f"fepi:presupuesto:{ejercicio if ejercicio is not None else 'historico'}:{programa}"
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"), {"clave": clave})


def _movimientos(db: Session, ejercicio: int | None = None) -> list[MovimientoPresupuesto]:
    consulta = select(MovimientoPresupuesto).order_by(MovimientoPresupuesto.fecha, MovimientoPresupuesto.id)
    if ejercicio is not None:
        consulta = consulta.where(MovimientoPresupuesto.ejercicio == ejercicio)
    return list(db.scalars(consulta))


def saldos_disponibles(db: Session, ejercicio: int | None = None) -> dict[str, int]:
    return disponibilidad(_movimientos(db), ejercicio)


def lectura(db: Session, programa: str, ejercicio: int | None = None) -> dict:
    movimientos = _movimientos(db)
    datos = resumen(programa, movimientos, ejercicio)
    datos["ejercicios"] = sorted({mov.ejercicio for mov in movimientos if mov.ejercicio is not None})
    return datos


def marcas_publicadas(db: Session, ejercicio: int | None = None) -> dict[str, dict]:
    ultimas = select(func.max(MovimientoPresupuesto.id)).where(MovimientoPresupuesto.tipo.in_(MARCAS))
    if ejercicio is not None:
        ultimas = ultimas.where(MovimientoPresupuesto.ejercicio == ejercicio)
    ultimas = ultimas.group_by(MovimientoPresupuesto.programa)
    marcas = {clave: {} for clave in PARTIDAS_2026}
    for mov in db.scalars(select(MovimientoPresupuesto).where(MovimientoPresupuesto.id.in_(ultimas))):
        if mov.programa in marcas:
            marcas[mov.programa] = dict((mov.detalle or {}).get("solicitudes") or {})
    return marcas


def _operacion(db: Session, operacion_id: str) -> MovimientoPresupuesto | None:
    if not operacion_id:
        return None
    return db.scalar(select(MovimientoPresupuesto).where(MovimientoPresupuesto.operacion_id == operacion_id))


def _comprobar_repeticion(previo: MovimientoPresupuesto, **datos) -> None:
    """La misma clave solo se repite con el mismo contenido."""
    for campo, valor in datos.items():
        if getattr(previo, campo) != valor:
            raise Conflicto("La operación ya se registró con otro contenido")


def registrar_movimiento(db: Session, programa: str, fecha: date, usuario_id: int, *, tipo: str,
                         monto: int, motivo: str, ejercicio: int, acuerdo: str = "", origen: str = "",
                         sesion: str = "", fuente: str = "", detalle: dict | None = None,
                         operacion_id: str = "") -> MovimientoPresupuesto | None:
    """Escribe un movimiento. Devuelve None si la operación ya se registró igual."""
    bloquear_partida(db, programa, ejercicio)
    previo = _operacion(db, operacion_id)
    if previo is not None:
        _comprobar_repeticion(
            previo, programa=programa, ejercicio=ejercicio, tipo=tipo, monto=monto, fecha=fecha,
            motivo=motivo, acuerdo=acuerdo, origen=origen, fuente=fuente,
        )
        return None
    if tipo in {"bolsa_asignada", "adecuacion"}:
        validar_saldo(programa, _movimientos(db, ejercicio), tipo, monto, ejercicio)
    return _escribir(db, programa, fecha, usuario_id, ejercicio=ejercicio, tipo=tipo, monto=monto,
                     motivo=motivo, acuerdo=acuerdo, origen=origen, sesion=sesion, fuente=fuente,
                     detalle=detalle, operacion_id=operacion_id)


def _escribir(db: Session, programa: str, fecha: date, usuario_id: int, *, ejercicio: int, tipo: str,
              monto: int, motivo: str, acuerdo: str = "", origen: str = "", sesion: str = "",
              fuente: str = "", detalle: dict | None = None,
              operacion_id: str = "") -> MovimientoPresupuesto:
    fila = MovimientoPresupuesto(
        programa=programa, ejercicio=ejercicio, fecha=fecha, usuario_id=usuario_id, tipo=tipo, monto=monto,
        motivo=motivo, acuerdo=acuerdo, origen=origen, sesion=sesion, fuente=fuente,
        detalle=detalle if detalle is not None else null(),
        operacion_id=operacion_id or None,
    )
    db.add(fila)
    db.flush()
    return fila


def _verificar_publicacion(db: Session, programa: str, delta: int, ejercicio: int) -> None:
    if delta < 0:
        raise Conflicto("La publicación no puede reducir marcas sin una liberación explícita")
    if delta > 0:
        queda = disponibilidad(_movimientos(db, ejercicio), ejercicio)[programa]
        if delta > queda:
            raise DatoInvalido(f"La publicación pasa de la bolsa disponible ({queda} pesos)")


def validar_publicacion(db: Session, programa: str, beneficiarios: list[tuple[int, str | None]],
                        ejercicio: int) -> None:
    """Reserva lógica antes de escribir actos en otro servicio.

    Toma el mismo bloqueo de la partida que la escritura: la transacción local
    lo conserva hasta confirmar, de modo que la validación no puede quedar
    desactualizada por otro movimiento concurrente.
    """
    bloquear_partida(db, programa, ejercicio)
    previa = {str(k): int(v) for k, v in marcas_publicadas(db, ejercicio)[programa].items()}
    delta, _ = incremento_lista(previa, beneficiarios)
    _verificar_publicacion(db, programa, delta, ejercicio)


def anotar_lista_publicada(db: Session, programa: str, beneficiarios: list[tuple[int, str | None]],
                           sesion: str, acuerdo: str, fecha: date, usuario_id: int, ejercicio: int) -> None:
    bloquear_partida(db, programa, ejercicio)
    previa = {str(k): int(v) for k, v in marcas_publicadas(db, ejercicio)[programa].items()}
    delta, marca = incremento_lista(previa, beneficiarios)
    _verificar_publicacion(db, programa, delta, ejercicio)
    if delta > 0:
        _escribir(
            db, programa, fecha, usuario_id, ejercicio=ejercicio, tipo="lista_publicada", monto=delta,
            motivo="La resta la deja la publicación.", acuerdo=acuerdo[:120], sesion=sesion[:120],
            fuente=partida_de(programa).recurso, detalle={"solicitudes": marca},
        )


def liberar_lista(db: Session, programa: str, ejercicio: int, solicitudes: list[int], *,
                  motivo: str, acuerdo: str, sesion: str, fecha: date, usuario_id: int) -> dict:
    """Libera marcas publicadas de forma expresa. No se infiere de listas más cortas."""
    bloquear_partida(db, programa, ejercicio)
    previa = {str(k): int(v) for k, v in marcas_publicadas(db, ejercicio)[programa].items()}
    pedidas = tuple(str(solicitud) for solicitud in solicitudes)
    sin_marca = [solicitud for solicitud in pedidas if not previa.get(solicitud)]
    if sin_marca:
        raise Conflicto(f"Sin marca publicada que liberar: {', '.join(sin_marca)}")
    delta, marca = incremento_lista(previa, [], pedidas)
    fila = _escribir(
        db, programa, fecha, usuario_id, ejercicio=ejercicio, tipo="lista_liberada", monto=-delta,
        motivo=motivo, acuerdo=acuerdo[:120], sesion=sesion[:120],
        fuente=partida_de(programa).recurso, detalle={"solicitudes": marca},
    )
    return {"id": fila.id, "programa": programa, "ejercicio": ejercicio, "liberado": -delta, "marcas": marca}


def conciliar(db: Session, programa: str | None = None, ejercicio: int | None = None) -> dict:
    """Comprueba invariantes del libro: montos, tipos y marcas contra lo publicado."""
    programas = [programa] if programa else list(PARTIDAS_2026)
    diferencias: list[dict] = []
    resumen_programas = []
    for clave in programas:
        movimientos = [mov for mov in _movimientos(db, ejercicio) if mov.programa == clave]
        saldo = disponibilidad(movimientos, ejercicio)[clave]
        publicado = 0
        for mov in movimientos:
            if mov.monto <= 0:
                diferencias.append({"programa": clave, "movimiento": mov.id, "motivo": "Monto no positivo"})
            if mov.tipo == "lista_publicada":
                publicado += mov.monto
            elif mov.tipo == "lista_liberada":
                publicado -= mov.monto
            elif mov.tipo in {"bolsa_asignada", "aportacion", "reintegro", "adecuacion"}:
                continue
            else:
                diferencias.append({"programa": clave, "movimiento": mov.id, "motivo": "Tipo desconocido"})
        marcas = {str(k): int(v) for k, v in marcas_publicadas(db, ejercicio)[clave].items()}
        suma_marcas = sum(marcas.values())
        if suma_marcas != publicado:
            diferencias.append({
                "programa": clave,
                "motivo": "Las marcas no cuadran con lo publicado",
                "marcas": suma_marcas,
                "publicado": publicado,
            })
        resumen_programas.append({
            "programa": clave, "disponible": saldo, "publicado": publicado, "marcas": suma_marcas,
        })
    return {
        "programa": programa,
        "ejercicio": ejercicio,
        "programas": resumen_programas,
        "cuadra": not diferencias,
        "diferencias": diferencias,
    }
