"""Casos de uso del acta de sesión del Comité."""

from sqlalchemy.orm import Session

from app.general.acto_sesion import contexto, huella, validar
from app.infraestructura.persistencia import actos_sesion as persistencia
from app.programas.comite import sesion_de


def emitir(db: Session, *, datos: dict, actor: dict, operacion_id: str = "") -> dict:
    fila = contexto(datos)
    if operacion_id:
        previo = persistencia.repetir(db, operacion_id, programa=fila.programa)
        if previo is not None:
            return previo
    final = validar(fila, sesion_de(fila.programa))
    valor = huella(fila, actor["id"])
    return persistencia.emitir(
        db,
        programa=final.programa,
        sesion=final.sesion,
        acuerdo=final.acuerdo,
        fecha=final.fecha,
        asientos=final.asientos,
        evaluacion=final.evaluacion,
        actor_id=actor["id"],
        operacion_id=operacion_id or f"auto:{valor}"[:64],
        huella=valor,
    )


def consultar(db: Session, programa: str, sesion: str, acuerdo: str) -> dict | None:
    return persistencia.consultar(db, programa, sesion, acuerdo)


def revertir(db: Session, programa: str, sesion: str, acuerdo: str, *, motivo: str, actor: dict,
             operacion_id: str = "") -> dict:
    actual = persistencia.consultar(db, programa, sesion, acuerdo)
    if actual is None:
        raise persistencia.Ausente("No existe el acta de sesión")
    valor = huella(contexto({**actual, "asientos": actual["asientos"]}), actor["id"])
    return persistencia.revertir(
        db, programa, sesion, acuerdo,
        operacion_id=operacion_id or f"auto:{valor}:{actual['version']}"[:64],
        motivo=motivo, actor_id=actor["id"], huella=valor, version=actual["version"],
    )


def exportar(db: Session) -> dict:
    registros = persistencia.exportar(db)
    return {"servicio": "dictaminacion", "acto": "sesion-comite", "total": len(registros), "registros": registros}


def importar(db: Session, registros: list[dict], *, lote: str, actor: dict) -> dict:
    return persistencia.importar(db, registros, lote=lote, actor_id=actor["id"])


def reconciliar(db: Session, registros: list[dict]) -> dict:
    return persistencia.reconciliar(db, registros)


def revertir_importacion(db: Session, lote: str, *, actor: dict, operacion_id: str) -> dict:
    return persistencia.revertir_importacion(
        db, lote, operacion_id=operacion_id or f"reversion-sesion:{lote}", actor_id=actor["id"]
    )
