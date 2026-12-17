"""Persistencia de la verificación de la Comisión y de su bitácora idempotente."""

from datetime import date, datetime, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto, validar_version
from app.general.dictamen import Ausente
from app.infraestructura.modelos import EventoVerificacionComision, VerificacionComision


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def acto_de(fila: VerificacionComision) -> dict:
    return {
        "id": fila.id,
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa,
        "visita": fila.visita,
        "acuerdo": fila.acuerdo,
        "fecha": fila.fecha.isoformat(),
        "puntaje": fila.puntaje,
        "aval": bool(fila.aval),
        "integrantes": list(fila.integrantes or []),
        "anexo": dict(fila.anexo or {}),
        "observaciones": fila.observaciones,
        "irregularidades": list(fila.irregularidades or []),
        "referencia_documental": fila.referencia_documental,
        "emisor": fila.emisor,
        "version": int(fila.version or 0),
        "vigente": bool(fila.vigente) and fila.revertido_en is None,
        "estado_previo": fila.estado_previo,
        "dictamen_juridico": fila.dictamen_juridico,
        "dictamen_tecnico": fila.dictamen_tecnico,
        "puntaje_tecnico": fila.puntaje_tecnico,
        "revertido": fila.revertido_en is not None,
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "actualizado_en": fila.actualizado_en.isoformat() if fila.actualizado_en else None,
    }


def _evento(db: Session, operacion_id: str) -> EventoVerificacionComision | None:
    return db.scalar(
        select(EventoVerificacionComision).where(EventoVerificacionComision.operacion_id == operacion_id)
    )


def _repetir(evento: EventoVerificacionComision, solicitud_id: int, huella: str = "") -> dict:
    if evento.solicitud_id != solicitud_id:
        raise Conflicto("La operación ya se registró para otra solicitud")
    if huella and evento.huella != huella:
        raise Conflicto("La operación ya se registró con otro contenido")
    return dict(evento.datos or {})


def repetir(db: Session, operacion_id: str, *, solicitud_id: int, huella: str = "") -> dict | None:
    evento = _evento(db, operacion_id) if operacion_id else None
    return _repetir(evento, solicitud_id, huella) if evento is not None else None


def _bloquear(db: Session, solicitud_id: int) -> None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"),
            {"clave": f"fepi:comision:{solicitud_id}"},
        )


def _vigente(db: Session, solicitud_id: int, bloquear: bool = True) -> VerificacionComision | None:
    consulta = (
        select(VerificacionComision)
        .where(VerificacionComision.solicitud_id == solicitud_id, VerificacionComision.vigente.is_(True))
        .order_by(VerificacionComision.version.desc())
    )
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def _acto(db: Session, solicitud_id: int, visita: str, acuerdo: str) -> VerificacionComision | None:
    return db.scalar(
        select(VerificacionComision).where(
            VerificacionComision.solicitud_id == solicitud_id,
            VerificacionComision.visita == visita,
            VerificacionComision.acuerdo == acuerdo,
        )
    )


def _siguiente_version(db: Session, solicitud_id: int) -> int:
    actual = db.scalar(
        select(func.max(VerificacionComision.version)).where(VerificacionComision.solicitud_id == solicitud_id)
    )
    return int(actual or 0) + 1


def _evento_nuevo(db: Session, acto: VerificacionComision, *, tipo: str, operacion_id: str, huella: str,
                  actor_id: int, datos: dict) -> None:
    db.add(
        EventoVerificacionComision(
            verificacion_id=acto.id, solicitud_id=acto.solicitud_id, tipo=tipo, version=acto.version,
            operacion_id=operacion_id, huella=huella, actor_id=actor_id, datos=datos, creado_en=_ahora(),
        )
    )


def emitir(db: Session, *, datos: dict, actor_id: int, operacion_id: str, huella: str) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, datos["solicitud_id"], huella)
    solicitud_id = datos["solicitud_id"]
    _bloquear(db, solicitud_id)
    existente = _acto(db, solicitud_id, datos["visita"], datos["acuerdo"])
    if existente is not None:
        if (existente.puntaje, existente.aval, existente.fecha.isoformat()) != (
            datos["puntaje"], datos["aval"], datos["fecha"].isoformat()
        ):
            raise Conflicto("La visita y el acuerdo ya tienen otra verificación")
        return acto_de(existente)
    actual = _vigente(db, solicitud_id)
    if actual is not None and actual.revertido_en is None:
        actual.vigente = False
        actual.actualizado_en = _ahora()
        db.flush()
    fila = VerificacionComision(
        solicitud_id=solicitud_id,
        programa=datos["programa"],
        visita=datos["visita"],
        acuerdo=datos["acuerdo"],
        fecha=datos["fecha"],
        puntaje=datos["puntaje"],
        aval=datos["aval"],
        integrantes=datos["integrantes"],
        anexo=datos["anexo"],
        observaciones=datos["observaciones"],
        irregularidades=datos["irregularidades"],
        referencia_documental=datos["referencia_documental"],
        emisor=datos["emisor"],
        actor_id=actor_id,
        version=_siguiente_version(db, solicitud_id),
        vigente=True,
        estado_previo=datos["estado_previo"],
        dictamen_juridico=datos["dictamen_juridico"],
        dictamen_tecnico=datos["dictamen_tecnico"],
        puntaje_tecnico=datos["puntaje_tecnico"],
        creado_en=_ahora(),
    )
    db.add(fila)
    db.flush()
    respuesta = acto_de(fila)
    _evento_nuevo(db, fila, tipo="emision", operacion_id=operacion_id, huella=huella, actor_id=actor_id,
                  datos=respuesta)
    db.commit()
    return respuesta


def consultar(db: Session, solicitud_id: int) -> dict | None:
    acto = _vigente(db, solicitud_id, bloquear=False)
    if acto is None or acto.revertido_en is not None:
        return None
    return acto_de(acto)


def historial(db: Session, solicitud_id: int) -> list[dict]:
    filas = db.scalars(
        select(VerificacionComision)
        .where(VerificacionComision.solicitud_id == solicitud_id)
        .order_by(VerificacionComision.version)
    ).all()
    return [acto_de(fila) for fila in filas]


def revertir(db: Session, solicitud_id: int, *, motivo: str, actor_id: int, huella: str, version: int,
             operacion_id: str) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id, huella)
    _bloquear(db, solicitud_id)
    actual = _vigente(db, solicitud_id)
    if actual is None or actual.revertido_en is not None:
        raise Ausente("No existe la verificación vigente")
    validar_version(int(actual.version or 0), version)
    actual.vigente = False
    actual.revertido_en = _ahora()
    actual.actualizado_en = _ahora()
    respuesta = {**acto_de(actual), "motivo_reversion": motivo}
    _evento_nuevo(db, actual, tipo="reversion", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta
