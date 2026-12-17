"""Persistencia de las resoluciones del Comité y de su bitácora idempotente."""

import hashlib
import json
from datetime import date, datetime, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto, validar_version
from app.general.dictamen import Ausente
from app.infraestructura.modelos import EventoResolucionComite, PublicacionResolucion, ResolucionComite


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _fecha(valor) -> str:
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor or "")


def acto_de(fila: ResolucionComite) -> dict:
    return {
        "id": fila.id,
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa,
        "resultado": fila.resultado,
        "sesion": fila.sesion,
        "acuerdo": fila.acuerdo,
        "fecha": _fecha(fila.fecha),
        "motivo": fila.motivo,
        "observaciones": fila.observaciones,
        "emisor": fila.emisor,
        "version": int(fila.version or 0),
        "vigente": bool(fila.vigente) and fila.revertido_en is None,
        "estado_previo": fila.estado_previo,
        "dictamen_juridico": fila.dictamen_juridico,
        "dictamen_tecnico": fila.dictamen_tecnico,
        "origen": fila.origen,
        "revertido": fila.revertido_en is not None,
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "actualizado_en": fila.actualizado_en.isoformat() if fila.actualizado_en else None,
    }


def _evento(db: Session, operacion_id: str) -> EventoResolucionComite | None:
    return db.scalar(select(EventoResolucionComite).where(EventoResolucionComite.operacion_id == operacion_id))


def _repetir(evento: EventoResolucionComite, solicitud_id: int, huella: str = "") -> dict:
    if evento.solicitud_id != solicitud_id:
        raise Conflicto("La operación ya se registró para otra solicitud")
    if huella and evento.huella != huella:
        raise Conflicto("La operación ya se registró con otro contenido")
    return dict(evento.datos or {})


def repetir(db: Session, operacion_id: str, *, solicitud_id: int, huella: str = "") -> dict | None:
    """Reintento de una operación ya confirmada. No vuelve a escribir."""
    evento = _evento(db, operacion_id) if operacion_id else None
    if evento is None:
        return None
    return _repetir(evento, solicitud_id, huella)


def _bloquear(db: Session, solicitud_id: int) -> None:
    """Serializa los actos de una solicitud. La transacción libera el bloqueo."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"),
            {"clave": f"fepi:resolucion:{solicitud_id}"},
        )


def _vigente(db: Session, solicitud_id: int, bloquear: bool = True) -> ResolucionComite | None:
    consulta = (
        select(ResolucionComite)
        .where(ResolucionComite.solicitud_id == solicitud_id, ResolucionComite.vigente.is_(True))
        .order_by(ResolucionComite.version.desc())
    )
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def _acto(db: Session, solicitud_id: int, sesion: str, acuerdo: str) -> ResolucionComite | None:
    return db.scalar(
        select(ResolucionComite).where(
            ResolucionComite.solicitud_id == solicitud_id,
            ResolucionComite.sesion == sesion,
            ResolucionComite.acuerdo == acuerdo,
        )
    )


def _siguiente_version(db: Session, solicitud_id: int) -> int:
    actual = db.scalar(select(func.max(ResolucionComite.version)).where(ResolucionComite.solicitud_id == solicitud_id))
    return int(actual or 0) + 1


def _evento_nuevo(db: Session, acto: ResolucionComite, *, tipo: str, operacion_id: str, huella: str,
                  actor_id: int, datos: dict) -> None:
    db.add(
        EventoResolucionComite(
            resolucion_id=acto.id, solicitud_id=acto.solicitud_id, tipo=tipo, version=acto.version,
            operacion_id=operacion_id, huella=huella, actor_id=actor_id, datos=datos, creado_en=_ahora(),
        )
    )


def _guardar(
    db: Session,
    *,
    solicitud_id: int,
    programa: str,
    resultado: str,
    sesion: str,
    acuerdo: str,
    fecha: date,
    motivo: str,
    observaciones: str,
    emisor: str,
    actor_id: int,
    estado_previo: str,
    juridico: str,
    tecnico: str,
    origen: str,
    operacion_id: str,
    huella: str,
    tipo: str = "emision",
) -> dict:
    """Registra un acto nuevo. El bloqueo y la transacción los controla el llamador."""
    existente = _acto(db, solicitud_id, sesion, acuerdo)
    if existente is not None:
        if (existente.resultado, _fecha(existente.fecha)) != (resultado, _fecha(fecha)):
            raise Conflicto("La sesión y el acuerdo ya tienen otra resolución")
        return acto_de(existente)
    actual = _vigente(db, solicitud_id)
    if actual is not None and actual.revertido_en is None:
        actual.vigente = False
        actual.actualizado_en = _ahora()
        db.flush()
    fila = ResolucionComite(
        solicitud_id=solicitud_id,
        programa=programa,
        resultado=resultado,
        sesion=sesion,
        acuerdo=acuerdo,
        fecha=fecha,
        motivo=motivo,
        observaciones=observaciones,
        emisor=emisor,
        actor_id=actor_id,
        version=_siguiente_version(db, solicitud_id),
        vigente=True,
        estado_previo=estado_previo,
        dictamen_juridico=juridico,
        dictamen_tecnico=tecnico,
        origen=origen,
        creado_en=_ahora(),
    )
    db.add(fila)
    db.flush()
    respuesta = acto_de(fila)
    _evento_nuevo(db, fila, tipo=tipo, operacion_id=operacion_id, huella=huella, actor_id=actor_id, datos=respuesta)
    return respuesta


def emitir(db: Session, *, solicitud_id: int, programa: str, resultado: str, sesion: str, acuerdo: str,
           fecha: date, motivo: str, observaciones: str, emisor: str, actor_id: int, estado_previo: str,
           juridico: str, tecnico: str, version_esperada: int, operacion_id: str, huella: str,
           origen: str = "") -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id)
    _bloquear(db, solicitud_id)
    actual = _vigente(db, solicitud_id)
    if actual is not None and actual.revertido_en is None and version_esperada and actual.version != version_esperada:
        raise Conflicto("La resolución cambió desde la lectura")
    respuesta = _guardar(
        db, solicitud_id=solicitud_id, programa=programa, resultado=resultado, sesion=sesion,
        acuerdo=acuerdo, fecha=fecha, motivo=motivo, observaciones=observaciones, emisor=emisor,
        actor_id=actor_id, estado_previo=estado_previo, juridico=juridico, tecnico=tecnico,
        origen=origen, operacion_id=operacion_id, huella=huella,
    )
    db.commit()
    return respuesta


def publicar(db: Session, *, cuerpo: dict, decisiones: list[dict], actor_id: int, operacion_id: str,
             huella: str) -> dict:
    previa = db.get(PublicacionResolucion, operacion_id)
    if previa is not None:
        if previa.huella != huella:
            raise Conflicto("La operación ya se registró con otro contenido")
        return json.loads(previa.respuesta)
    programa = str(cuerpo.get("programa") or "").upper()
    sesion = str(cuerpo.get("sesion") or "").strip()
    acuerdo = str(cuerpo.get("acuerdo") or "").strip()
    fecha = date.fromisoformat(str(cuerpo.get("fecha")))
    motivo_acta = str(cuerpo.get("motivo") or "")
    renglones = {int(fila["dictamenes"]["referencia"]): fila for fila in cuerpo.get("renglones") or []}
    for solicitud_id in sorted(renglones):
        _bloquear(db, solicitud_id)
    actos = []
    try:
        for decision in decisiones:
            solicitud_id = int(decision["referencia"])
            renglon = renglones[solicitud_id]
            par = renglon.get("dictamenes") or {}
            actual = _vigente(db, solicitud_id)
            if actual is not None and actual.revertido_en is None and actual.resultado == decision["resultado"]:
                # El lugar no cambió: la resolución vigente sigue siendo el acto.
                actos.append(acto_de(actual))
                continue
            acto = _guardar(
                db, solicitud_id=solicitud_id, programa=programa, resultado=decision["resultado"],
                sesion=sesion, acuerdo=acuerdo, fecha=fecha, motivo=str(decision.get("aviso") or ""),
                observaciones=motivo_acta, emisor="Comité de Admisión", actor_id=actor_id,
                estado_previo=str(par.get("estado") or ""), juridico=str(par.get("juridico") or ""),
                tecnico=str(par.get("tecnico") or ""), origen="publicacion",
                operacion_id=f"lote:{huella[:16]}:{solicitud_id}"[:64], huella=huella,
            )
            actos.append(acto)
        respuesta = {
            "operacion_id": operacion_id,
            "programa": programa,
            "sesion": sesion,
            "acuerdo": acuerdo,
            "fecha": fecha.isoformat(),
            "actos": actos,
        }
        db.add(
            PublicacionResolucion(
                operacion_id=operacion_id, huella=huella, programa=programa, sesion=sesion,
                acuerdo=acuerdo, respuesta=json.dumps(respuesta), creado_en=_ahora(),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return respuesta


def consultar(db: Session, solicitud_id: int) -> dict | None:
    acto = _vigente(db, solicitud_id, bloquear=False)
    if acto is None or acto.revertido_en is not None:
        return None
    return acto_de(acto)


def historial(db: Session, solicitud_id: int) -> list[dict]:
    filas = db.scalars(
        select(ResolucionComite)
        .where(ResolucionComite.solicitud_id == solicitud_id)
        .order_by(ResolucionComite.version)
    ).all()
    return [acto_de(fila) for fila in filas]


def revertir(db: Session, solicitud_id: int, *, motivo: str, actor_id: int, huella: str,
             version: int, operacion_id: str) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id)
    _bloquear(db, solicitud_id)
    actual = _vigente(db, solicitud_id)
    if actual is None or actual.revertido_en is not None:
        raise Ausente("No existe la resolución vigente")
    validar_version(int(actual.version or 0), version)
    actual.vigente = False
    actual.revertido_en = _ahora()
    actual.actualizado_en = _ahora()
    respuesta = {**acto_de(actual), "motivo_reversion": motivo}
    _evento_nuevo(db, actual, tipo="reversion", operacion_id=operacion_id, huella=huella,
                  actor_id=actor_id, datos=respuesta)
    db.commit()
    return respuesta


def exportar(db: Session) -> list[dict]:
    filas = db.scalars(select(ResolucionComite).order_by(ResolucionComite.id)).all()
    return [acto_de(fila) for fila in filas]


def _huella_registro(registro: dict) -> str:
    datos = {clave: registro.get(clave) for clave in (
        "solicitud_id", "programa", "resultado", "sesion", "acuerdo", "fecha", "motivo",
        "observaciones", "version", "vigente", "dictamen_juridico", "dictamen_tecnico",
    )}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, default=str).encode()).hexdigest()


def importar(db: Session, registros: list[dict], *, lote: str, actor_id: int = 0) -> dict:
    resumen = {"lote": lote, "total": len(registros), "importados": 0, "existentes": 0, "conflictos": []}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("El registro importado no es un objeto")
        solicitud_id = int(registro.get("solicitud_id") or 0)
        sesion = str(registro.get("sesion") or "").strip()
        acuerdo = str(registro.get("acuerdo") or "").strip()
        if solicitud_id <= 0 or not sesion or not acuerdo:
            raise ValueError("El registro importado no tiene solicitud, sesión y acuerdo")
        huella = str(registro.get("huella") or "") or _huella_registro(registro)
        operacion_id = f"migracion:{lote}:{solicitud_id}:{sesion}:{acuerdo}"[:64]
        if _evento(db, operacion_id) is not None:
            resumen["existentes"] += 1
            continue
        _bloquear(db, solicitud_id)
        existente = _acto(db, solicitud_id, sesion, acuerdo)
        if existente is not None:
            resumen["conflictos"].append({"solicitud_id": solicitud_id, "sesion": sesion,
                                          "acuerdo": acuerdo, "motivo": "Ya existe un acto distinto"})
            continue
        vigente = bool(registro.get("vigente"))
        if vigente:
            actual = _vigente(db, solicitud_id)
            if actual is not None:
                actual.vigente = False
                actual.actualizado_en = _ahora()
                db.flush()
        fila = ResolucionComite(
            solicitud_id=solicitud_id,
            programa=str(registro.get("programa") or "").upper(),
            resultado=str(registro.get("resultado") or ""),
            sesion=sesion,
            acuerdo=acuerdo,
            fecha=date.fromisoformat(str(registro.get("fecha"))),
            motivo=str(registro.get("motivo") or ""),
            observaciones=str(registro.get("observaciones") or ""),
            emisor=str(registro.get("emisor") or ""),
            actor_id=actor_id,
            version=int(registro.get("version") or 1),
            vigente=vigente,
            estado_previo=str(registro.get("estado_previo") or ""),
            dictamen_juridico=str(registro.get("dictamen_juridico") or ""),
            dictamen_tecnico=str(registro.get("dictamen_tecnico") or ""),
            origen="importacion",
            creado_en=_ahora(),
            actualizado_en=_ahora(),
        )
        db.add(fila)
        db.flush()
        _evento_nuevo(db, fila, tipo="importacion", operacion_id=operacion_id, huella=huella,
                      actor_id=actor_id, datos=acto_de(fila))
        db.commit()
        resumen["importados"] += 1
    return resumen


def reconciliar(db: Session, registros: list[dict]) -> dict:
    diferencias = []
    origen = {}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("El registro de origen no es un objeto")
        clave = (int(registro.get("solicitud_id") or 0), str(registro.get("sesion") or ""),
                 str(registro.get("acuerdo") or ""))
        if not all(clave):
            raise ValueError("El registro de origen no tiene solicitud, sesión y acuerdo")
        origen[clave] = registro
    destino = {
        (fila.solicitud_id, fila.sesion, fila.acuerdo): fila
        for fila in db.scalars(select(ResolucionComite)).all()
    }
    for clave, registro in sorted(origen.items()):
        fila = destino.get(clave)
        if fila is None:
            diferencias.append({"clave": clave, "motivo": "Falta el acto en Dictaminación"})
            continue
        if fila.revertido_en is not None:
            diferencias.append({"clave": clave, "motivo": "Acto revertido"})
            continue
        if (fila.resultado, _fecha(fila.fecha)) != (
            str(registro.get("resultado") or ""), _fecha(registro.get("fecha")),
        ):
            diferencias.append({"clave": clave, "motivo": "Resultado o fecha distintos"})
        ultimo = db.scalar(
            select(EventoResolucionComite)
            .where(EventoResolucionComite.resolucion_id == fila.id)
            .order_by(EventoResolucionComite.id.desc())
        )
        esperada = str(registro.get("huella") or "") or _huella_registro(registro)
        if ultimo is None or ultimo.huella != esperada:
            diferencias.append({"clave": clave, "motivo": "Huella de origen distinta"})
    return {"origen": len(origen), "destino": len(destino), "diferencias": diferencias, "cuadra": not diferencias}


def revertir_importacion(db: Session, lote: str, *, operacion_id: str, actor_id: int = 0) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return dict(evento.datos or {})
    prefijo = f"migracion:{lote}:"
    revertidos = []
    primero = None
    for acto in db.scalars(select(ResolucionComite).order_by(ResolucionComite.id)).all():
        ultimo = db.scalar(
            select(EventoResolucionComite)
            .where(EventoResolucionComite.resolucion_id == acto.id)
            .order_by(EventoResolucionComite.id.desc())
        )
        if ultimo is None or not ultimo.operacion_id.startswith(prefijo) or ultimo.tipo != "importacion":
            continue
        if acto.revertido_en is not None:
            continue
        era_vigente = bool(acto.vigente)
        acto.vigente = False
        acto.revertido_en = _ahora()
        acto.actualizado_en = _ahora()
        if era_vigente:
            anterior = db.scalar(
                select(ResolucionComite)
                .where(
                    ResolucionComite.solicitud_id == acto.solicitud_id,
                    ResolucionComite.id != acto.id,
                    ResolucionComite.revertido_en.is_(None),
                )
                .order_by(ResolucionComite.version.desc())
            )
            if anterior is not None:
                anterior.vigente = True
                anterior.actualizado_en = _ahora()
        revertidos.append({"solicitud_id": acto.solicitud_id, "sesion": acto.sesion, "acuerdo": acto.acuerdo})
        primero = primero or acto.id
    datos = {"lote": lote, "revertidos": revertidos, "total": len(revertidos)}
    if primero is not None:
        db.add(
            EventoResolucionComite(
                resolucion_id=primero, solicitud_id=0, tipo="reversion-migracion", version=0,
                operacion_id=operacion_id, huella="", actor_id=actor_id, datos=datos, creado_en=_ahora(),
            )
        )
        db.commit()
    return datos
