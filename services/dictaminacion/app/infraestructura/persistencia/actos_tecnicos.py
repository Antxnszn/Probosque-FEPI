"""Persistencia del acto técnico y de su bitácora idempotente."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto, validar_version
from app.general.dictamen import Ausente
from app.infraestructura.modelos import DictamenTecnico, EventoDictamenTecnico


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def acto_de(fila: DictamenTecnico) -> dict:
    return {
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa or "",
        "marca": fila.marca or "",
        "estado": fila.estado or "",
        "gabinete": dict(fila.gabinete or {}),
        "superficie": fila.superficie or "",
        "justificacion": fila.justificacion or "",
        "fundamentacion": fila.fundamentacion or "",
        "excepciones": fila.excepciones or "",
        "emisor": fila.emisor or "",
        "version": int(fila.version or 0),
        "estado_previo": fila.estado_previo or "",
        "dictamen_previo": fila.dictamen_previo or "",
        "datos_previos": dict(fila.datos_previos or {}),
        "documento_estado": fila.documento_estado or "",
        "documento_id": fila.documento_id,
        "documento_ruta": fila.documento_ruta or "",
        "documento_huella": fila.documento_huella or "",
        "origen": fila.origen or "",
        "responsable_id": int(fila.cuenta_id or 0),
        "revertido": fila.revertido_en is not None,
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "actualizado_en": fila.actualizado_en.isoformat() if fila.actualizado_en else None,
    }


def _evento(db: Session, operacion_id: str) -> EventoDictamenTecnico | None:
    return db.scalar(
        select(EventoDictamenTecnico).where(EventoDictamenTecnico.operacion_id == operacion_id)
    )


def _repetir(evento: EventoDictamenTecnico, *, solicitud_id: int, actor_id: int) -> dict:
    if evento.solicitud_id != solicitud_id or evento.actor_id != actor_id:
        raise Conflicto("La operación ya se registró para otro expediente o responsable")
    return dict(evento.datos or {})


def _acto(db: Session, solicitud_id: int) -> DictamenTecnico | None:
    return db.scalar(
        select(DictamenTecnico).where(DictamenTecnico.solicitud_id == solicitud_id).with_for_update()
    )


def repetir(db: Session, operacion_id: str, *, solicitud_id: int, actor_id: int) -> dict | None:
    evento = _evento(db, operacion_id) if operacion_id else None
    return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id) if evento else None


def _evento_nuevo(db: Session, acto: DictamenTecnico, *, tipo: str, operacion_id: str,
                  huella: str, actor_id: int, datos: dict) -> None:
    db.add(
        EventoDictamenTecnico(
            dictamen_id=acto.id,
            solicitud_id=acto.solicitud_id,
            tipo=tipo,
            version=acto.version,
            operacion_id=operacion_id,
            huella=huella,
            actor_id=actor_id,
            datos=datos,
            creado_en=_ahora(),
        )
    )


def emitir(db: Session, *, solicitud_id: int, version: int, datos: dict, previos: dict,
           actor_id: int, operacion_id: str, huella: str) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)
    acto = _acto(db, solicitud_id)
    if acto is None:
        acto = DictamenTecnico(solicitud_id=solicitud_id, cuenta_id=actor_id, creado_en=_ahora(), version=0)
        db.add(acto)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise Conflicto("Otro dictamen técnico se registró al mismo tiempo; recarga antes de continuar") from None
    if acto.marca and acto.revertido_en is None:
        raise Conflicto("La solicitud ya tiene un dictamen técnico vigente")
    validar_version(int(acto.version or 0), version)
    acto.version = int(acto.version or 0) + 1
    acto.cuenta_id = actor_id
    for campo, valor in {**datos, **previos}.items():
        setattr(acto, campo, valor)
    acto.procede = acto.marca == "factible"
    acto.documento_estado = "pendiente"
    acto.documento_id = None
    acto.documento_ruta = ""
    acto.documento_huella = ""
    acto.origen = "acto"
    acto.revertido_en = None
    acto.actualizado_en = _ahora()
    db.flush()
    respuesta = acto_de(acto)
    _evento_nuevo(db, acto, tipo="emision", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta


def registrar_documento(db: Session, solicitud_id: int, *, operacion_id: str, documento_id: int,
                        ruta: str, huella: str, actor_id: int) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)
    acto = _acto(db, solicitud_id)
    if acto is None or not acto.marca:
        raise Ausente("No existe dictamen técnico para la solicitud")
    if acto.revertido_en is not None:
        raise Conflicto("El dictamen técnico está revertido")
    if acto.documento_id not in (None, documento_id):
        raise Conflicto("El dictamen ya tiene otro documento confirmado")
    acto.documento_id = documento_id
    acto.documento_ruta = ruta
    acto.documento_huella = huella
    acto.documento_estado = "confirmado"
    acto.actualizado_en = _ahora()
    respuesta = acto_de(acto)
    _evento_nuevo(db, acto, tipo="documento", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta


def revertir(db: Session, solicitud_id: int, *, operacion_id: str, motivo: str, actor_id: int,
             huella: str, version: int) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)
    acto = _acto(db, solicitud_id)
    if acto is None or not acto.marca:
        raise Ausente("No existe dictamen técnico para la solicitud")
    if acto.revertido_en is not None:
        raise Conflicto("El dictamen técnico ya está revertido")
    validar_version(int(acto.version or 0), version)
    acto.version = int(acto.version or 0) + 1
    acto.revertido_en = _ahora()
    acto.documento_estado = "revertido"
    acto.actualizado_en = _ahora()
    respuesta = {**acto_de(acto), "motivo": motivo}
    _evento_nuevo(db, acto, tipo="reversion", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta


def consultar(db: Session, solicitud_id: int) -> dict | None:
    fila = db.scalar(select(DictamenTecnico).where(DictamenTecnico.solicitud_id == solicitud_id))
    return acto_de(fila) if fila is not None and fila.marca else None


def exportar(db: Session) -> list[dict]:
    filas = db.scalars(select(DictamenTecnico).order_by(DictamenTecnico.solicitud_id)).all()
    return [acto_de(fila) for fila in filas if fila.marca]


def importar(db: Session, registros: list[dict], *, lote: str, actor_id: int = 0) -> dict:
    resumen = {"lote": lote, "total": len(registros), "importados": 0, "existentes": 0, "conflictos": []}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("El registro importado no es un objeto")
        solicitud_id = registro.get("solicitud_id")
        if not isinstance(solicitud_id, int) or isinstance(solicitud_id, bool) or solicitud_id <= 0:
            raise ValueError("El registro importado no tiene solicitud_id")
        marca = str(registro.get("marca") or "").strip().lower()
        if marca not in {"factible", "no_factible"}:
            raise ValueError(f"La solicitud {solicitud_id} no tiene una marca técnica importable")
        huella = str(registro.get("huella") or "")
        if not huella:
            import hashlib
            import json
            huella = hashlib.sha256(json.dumps(registro, sort_keys=True, default=str).encode()).hexdigest()
        operacion_id = f"migracion:{lote}:{solicitud_id}:{huella[:20]}"[:64]
        if _evento(db, operacion_id) is not None:
            resumen["existentes"] += 1
            continue
        acto = _acto(db, solicitud_id)
        if acto is not None and acto.marca and acto.revertido_en is None:
            resumen["conflictos"].append({"solicitud_id": solicitud_id, "motivo": "Ya existe un acto técnico distinto"})
            continue
        if acto is None:
            acto = DictamenTecnico(solicitud_id=solicitud_id, cuenta_id=actor_id, creado_en=_ahora(), version=0)
            db.add(acto)
            db.flush()
        acto.version = int(acto.version or 0) + 1
        acto.programa = str(registro.get("programa") or "")
        acto.marca = marca
        acto.estado = "dictaminada_tecnico"
        acto.gabinete = dict(registro.get("gabinete") or {})
        acto.superficie = str(registro.get("superficie") or "")
        acto.justificacion = str(registro.get("justificacion") or "")
        acto.fundamentacion = str(registro.get("fundamentacion") or "")
        acto.excepciones = str(registro.get("excepciones") or "")
        acto.emisor = str(registro.get("emisor") or "")
        acto.procede = marca == "factible"
        acto.estado_previo = "dictaminada_juridico"
        acto.dictamen_previo = ""
        acto.datos_previos = {}
        documento = registro.get("documento") or {}
        acto.documento_estado = "confirmado" if documento else "historico_sin_documento"
        acto.documento_id = documento.get("id")
        acto.documento_ruta = str(documento.get("ruta") or "")
        acto.documento_huella = str(documento.get("sha256") or "")
        acto.origen = "migracion"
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
        solicitud_id = registro.get("solicitud_id") if isinstance(registro, dict) else None
        if not isinstance(solicitud_id, int) or solicitud_id <= 0:
            raise ValueError("El registro de origen no tiene solicitud_id")
        origen[solicitud_id] = registro
    destino = {fila.solicitud_id: fila for fila in db.scalars(select(DictamenTecnico)).all() if fila.marca}
    for solicitud_id, registro in sorted(origen.items()):
        fila = destino.get(solicitud_id)
        if fila is None:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Falta el acto técnico en Dictaminación"})
            continue
        if fila.marca != str(registro.get("marca") or "").strip().lower():
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Marca técnica distinta"})
        if fila.revertido_en is not None:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Acto técnico revertido"})
            continue
        documento = registro.get("documento") or {}
        if documento.get("id") and fila.documento_id and documento["id"] != fila.documento_id:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Documento técnico distinto"})
        ultimo = db.scalar(
            select(EventoDictamenTecnico)
            .where(EventoDictamenTecnico.dictamen_id == fila.id)
            .where(EventoDictamenTecnico.tipo == "importacion")
            .order_by(EventoDictamenTecnico.id.desc())
        )
        if ultimo is None or ultimo.huella != str(registro.get("huella") or ""):
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Huella de origen distinta"})
    return {"origen": len(origen), "destino": len(destino), "diferencias": diferencias, "cuadra": not diferencias}


def revertir_importacion(db: Session, lote: str, *, operacion_id: str, actor_id: int = 0) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return dict(evento.datos or {})
    prefijo = f"migracion:{lote}:"
    revertidos = []
    primero = None
    for acto in db.scalars(select(DictamenTecnico).where(DictamenTecnico.origen == "migracion")).all():
        ultimo = db.scalar(
            select(EventoDictamenTecnico)
            .where(EventoDictamenTecnico.dictamen_id == acto.id)
            .order_by(EventoDictamenTecnico.id.desc())
        )
        if ultimo is None or not ultimo.operacion_id.startswith(prefijo) or ultimo.tipo != "importacion":
            continue
        if acto.revertido_en is not None:
            continue
        acto.version = int(acto.version or 0) + 1
        acto.revertido_en = _ahora()
        acto.documento_estado = "revertido"
        acto.actualizado_en = _ahora()
        revertidos.append(acto.solicitud_id)
        primero = primero or acto.id
    datos = {"lote": lote, "revertidos": revertidos, "total": len(revertidos)}
    if primero is not None:
        db.add(
            EventoDictamenTecnico(
                dictamen_id=primero, solicitud_id=0, tipo="reversion-migracion", version=0,
                operacion_id=operacion_id, huella="", actor_id=actor_id, datos=datos, creado_en=_ahora(),
            )
        )
        db.commit()
    return datos
