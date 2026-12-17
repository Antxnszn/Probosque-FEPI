"""Persistencia del acta de sesión y de su bitácora idempotente."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto, validar_version
from app.general.dictamen import Ausente
from app.infraestructura.modelos import EventoSesionComite, SesionComite


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def acto_de(fila: SesionComite) -> dict:
    return {
        "id": fila.id,
        "programa": fila.programa,
        "sesion": fila.sesion,
        "acuerdo": fila.acuerdo,
        "fecha": fila.fecha,
        "asientos": list(fila.asientos or []),
        "evaluacion": dict(fila.evaluacion or {}),
        "version": int(fila.version or 0),
        "revertido": fila.revertido_en is not None,
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "actualizado_en": fila.actualizado_en.isoformat() if fila.actualizado_en else None,
    }


def _evento(db: Session, operacion_id: str) -> EventoSesionComite | None:
    return db.scalar(select(EventoSesionComite).where(EventoSesionComite.operacion_id == operacion_id))


def _repetir(evento: EventoSesionComite, programa: str) -> dict:
    if evento.programa != programa:
        raise Conflicto("La operación ya se registró para otro programa")
    return dict(evento.datos or {})


def _acto(db: Session, programa: str, sesion: str, acuerdo: str, bloquear: bool = True) -> SesionComite | None:
    consulta = select(SesionComite).where(
        SesionComite.programa == programa, SesionComite.sesion == sesion, SesionComite.acuerdo == acuerdo
    )
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def repetir(db: Session, operacion_id: str, *, programa: str) -> dict | None:
    evento = _evento(db, operacion_id) if operacion_id else None
    return _repetir(evento, programa) if evento else None


def _evento_nuevo(db: Session, acto: SesionComite, *, tipo: str, operacion_id: str, huella: str,
                  actor_id: int, datos: dict) -> None:
    db.add(
        EventoSesionComite(
            sesion_id=acto.id, programa=acto.programa, tipo=tipo, version=acto.version,
            operacion_id=operacion_id, huella=huella, actor_id=actor_id, datos=datos, creado_en=_ahora(),
        )
    )


def emitir(db: Session, *, programa: str, sesion: str, acuerdo: str, fecha: str, asientos: list[dict],
           evaluacion: dict, actor_id: int, operacion_id: str, huella: str) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, programa)
    acto = _acto(db, programa, sesion, acuerdo)
    if acto is None:
        acto = SesionComite(programa=programa, sesion=sesion, acuerdo=acuerdo, fecha=fecha, version=0, creado_en=_ahora())
        db.add(acto)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise Conflicto("Otra sesión con el mismo acta se registró al mismo tiempo") from None
    if acto.evaluacion and acto.revertido_en is None:
        raise Conflicto("La sesión y el acuerdo ya están registrados")
    acto.version = int(acto.version or 0) + 1
    acto.fecha = fecha
    acto.asientos = asientos
    acto.evaluacion = evaluacion
    acto.revertido_en = None
    acto.actualizado_en = _ahora()
    db.flush()
    respuesta = acto_de(acto)
    _evento_nuevo(db, acto, tipo="emision", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta


def consultar(db: Session, programa: str, sesion: str, acuerdo: str) -> dict | None:
    acto = _acto(db, programa, sesion, acuerdo, bloquear=False)
    return acto_de(acto) if acto is not None and acto.evaluacion else None


def revertir(db: Session, programa: str, sesion: str, acuerdo: str, *, operacion_id: str,
             motivo: str, actor_id: int, huella: str, version: int) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, programa)
    acto = _acto(db, programa, sesion, acuerdo)
    if acto is None or not acto.evaluacion:
        raise Ausente("No existe el acta de sesión")
    if acto.revertido_en is not None:
        raise Conflicto("El acta de sesión ya está revertida")
    validar_version(int(acto.version or 0), version)
    acto.version = int(acto.version or 0) + 1
    acto.revertido_en = _ahora()
    acto.actualizado_en = _ahora()
    respuesta = {**acto_de(acto), "motivo": motivo}
    _evento_nuevo(db, acto, tipo="reversion", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta


def exportar(db: Session) -> list[dict]:
    filas = db.scalars(select(SesionComite).order_by(SesionComite.id)).all()
    return [acto_de(fila) for fila in filas if fila.evaluacion]


def importar(db: Session, registros: list[dict], *, lote: str, actor_id: int = 0) -> dict:
    resumen = {"lote": lote, "total": len(registros), "importados": 0, "existentes": 0, "conflictos": []}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("El registro importado no es un objeto")
        programa = str(registro.get("programa") or "").strip().upper()
        sesion = str(registro.get("sesion") or "").strip()
        acuerdo = str(registro.get("acuerdo") or "").strip()
        if not programa or not sesion or not acuerdo:
            raise ValueError("El registro importado no tiene programa, sesión y acuerdo")
        huella = str(registro.get("huella") or "")
        if not huella:
            import hashlib
            import json
            huella = hashlib.sha256(json.dumps(registro, sort_keys=True, default=str).encode()).hexdigest()
        operacion_id = f"migracion:{lote}:{programa}:{sesion}:{acuerdo}"[:64]
        if _evento(db, operacion_id) is not None:
            resumen["existentes"] += 1
            continue
        acto = _acto(db, programa, sesion, acuerdo)
        if acto is not None and acto.evaluacion and acto.revertido_en is None:
            resumen["conflictos"].append({"programa": programa, "sesion": sesion, "acuerdo": acuerdo,
                                          "motivo": "Ya existe un acta distinta"})
            continue
        if acto is None:
            acto = SesionComite(programa=programa, sesion=sesion, acuerdo=acuerdo, fecha=str(registro.get("fecha") or ""), version=0, creado_en=_ahora())
            db.add(acto)
            db.flush()
        acto.version = int(acto.version or 0) + 1
        acto.fecha = str(registro.get("fecha") or "")
        acto.asientos = list(registro.get("asientos") or [])
        acto.evaluacion = dict(registro.get("evaluacion") or {})
        acto.revertido_en = None
        acto.actualizado_en = _ahora()
        db.flush()
        _evento_nuevo(db, acto, tipo="importacion", operacion_id=operacion_id, huella=huella,
                      actor_id=actor_id, datos=acto_de(acto))
        db.commit()
        resumen["importados"] += 1
    return resumen


def reconciliar(db: Session, registros: list[dict]) -> dict:
    diferencias = []
    origen = {}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("El registro de origen no es un objeto")
        clave = (str(registro.get("programa") or "").upper(), str(registro.get("sesion") or ""),
                 str(registro.get("acuerdo") or ""))
        if not all(clave):
            raise ValueError("El registro de origen no tiene programa, sesión y acuerdo")
        origen[clave] = registro
    destino = {
        (fila.programa, fila.sesion, fila.acuerdo): fila
        for fila in db.scalars(select(SesionComite)).all() if fila.evaluacion
    }
    for clave, registro in sorted(origen.items()):
        fila = destino.get(clave)
        if fila is None:
            diferencias.append({"clave": clave, "motivo": "Falta el acta en Dictaminación"})
            continue
        if fila.revertido_en is not None:
            diferencias.append({"clave": clave, "motivo": "Acta revertida"})
            continue
        if len(fila.asientos or []) != len(registro.get("asientos") or []):
            diferencias.append({"clave": clave, "motivo": "Conteo de asientos distinto"})
        ultimo = db.scalar(
            select(EventoSesionComite)
            .where(EventoSesionComite.sesion_id == fila.id)
            .where(EventoSesionComite.tipo == "importacion")
            .order_by(EventoSesionComite.id.desc())
        )
        if ultimo is None or ultimo.huella != str(registro.get("huella") or ""):
            diferencias.append({"clave": clave, "motivo": "Huella de origen distinta"})
    return {"origen": len(origen), "destino": len(destino), "diferencias": diferencias, "cuadra": not diferencias}


def revertir_importacion(db: Session, lote: str, *, operacion_id: str, actor_id: int = 0) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return dict(evento.datos or {})
    prefijo = f"migracion:{lote}:"
    revertidos = []
    primero = None
    for acto in db.scalars(select(SesionComite)).all():
        ultimo = db.scalar(
            select(EventoSesionComite)
            .where(EventoSesionComite.sesion_id == acto.id)
            .order_by(EventoSesionComite.id.desc())
        )
        if ultimo is None or not ultimo.operacion_id.startswith(prefijo) or ultimo.tipo != "importacion":
            continue
        if acto.revertido_en is not None:
            continue
        acto.version = int(acto.version or 0) + 1
        acto.revertido_en = _ahora()
        acto.actualizado_en = _ahora()
        revertidos.append({"programa": acto.programa, "sesion": acto.sesion, "acuerdo": acto.acuerdo})
        primero = primero or acto.id
    datos = {"lote": lote, "revertidos": revertidos, "total": len(revertidos)}
    if primero is not None:
        db.add(
            EventoSesionComite(
                sesion_id=primero, programa="", tipo="reversion-migracion", version=0,
                operacion_id=operacion_id, huella="", actor_id=actor_id, datos=datos, creado_en=_ahora(),
            )
        )
        db.commit()
    return datos
