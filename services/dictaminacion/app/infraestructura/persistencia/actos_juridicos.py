"""Persistencia del acto jurídico y de su bitácora idempotente."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto, huella_registro, validar_version
from app.general.dictamen import Ausente
from app.infraestructura.modelos import DictamenJuridico, EventoDictamenJuridico


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _lista(valor) -> list:
    return list(valor or [])


def acto_de(fila: DictamenJuridico) -> dict:
    return {
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa or "",
        "marca": fila.marca or "",
        "estado": fila.estado or "",
        "criterio": fila.criterio or "",
        "revision": _lista(fila.revision),
        "emisor": fila.emisor or "",
        "version": int(fila.version or 0),
        "estado_previo": fila.estado_previo or "",
        "dictamen_previo": fila.dictamen_previo or "",
        "revision_previa": _lista(fila.revision_previa),
        "documento_estado": fila.documento_estado or "",
        "documento_id": fila.documento_id,
        "documento_ruta": fila.documento_ruta or "",
        "documento_huella": fila.documento_huella or "",
        "origen": fila.origen or "",
        "revertido": fila.revertido_en is not None,
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "actualizado_en": fila.actualizado_en.isoformat() if fila.actualizado_en else None,
    }


def _evento(db: Session, operacion_id: str) -> EventoDictamenJuridico | None:
    return db.scalar(
        select(EventoDictamenJuridico).where(EventoDictamenJuridico.operacion_id == operacion_id)
    )


def _repetir(evento: EventoDictamenJuridico, *, solicitud_id: int, actor_id: int) -> dict:
    """La clave de operación identifica el comando: se devuelve su resultado original.

    Se rechaza reutilizarla para otro expediente o responsable; así un reintento es
    idempotente sin permitir mezclar actos.
    """
    if evento.solicitud_id != solicitud_id or evento.actor_id != actor_id:
        raise Conflicto("La operación ya se registró para otro expediente o responsable")
    return dict(evento.datos or {})


def _acto(db: Session, solicitud_id: int, bloquear: bool = False) -> DictamenJuridico | None:
    consulta = select(DictamenJuridico).where(DictamenJuridico.solicitud_id == solicitud_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def _evento_nuevo(db: Session, acto: DictamenJuridico, *, tipo: str, version: int, operacion_id: str,
                  huella: str, actor_id: int, datos: dict) -> EventoDictamenJuridico:
    evento = EventoDictamenJuridico(
        dictamen_id=acto.id,
        solicitud_id=acto.solicitud_id,
        tipo=tipo,
        version=version,
        operacion_id=operacion_id,
        huella=huella,
        actor_id=actor_id,
        datos=datos,
        creado_en=_ahora(),
    )
    db.add(evento)
    return evento


def emitir(db: Session, *, solicitud_id: int, programa: str, version: int, marca: str, estado: str,
           criterio: str, revision: list[dict], emisor: str, actor_id: int, operacion_id: str,
           huella: str, estado_previo: str, dictamen_previo: str, revision_previa: list[dict]) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)
    acto = _acto(db, solicitud_id, bloquear=True)
    if acto is None:
        acto = DictamenJuridico(
            solicitud_id=solicitud_id,
            cuenta_id=actor_id,
            procede=marca == "procedente",
            creado_en=_ahora(),
            version=0,
        )
        db.add(acto)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            acto = _acto(db, solicitud_id)
            if acto is not None and acto.marca:
                raise Conflicto("La solicitud ya tiene un dictamen jurídico vigente") from None
            raise Conflicto("Otro dictamen se registró al mismo tiempo; recarga antes de continuar") from None
    if acto.marca and acto.revertido_en is None:
        raise Conflicto("La solicitud ya tiene un dictamen jurídico vigente")
    validar_version(int(acto.version or 0), version)
    acto.version = int(acto.version or 0) + 1
    acto.cuenta_id = actor_id
    acto.programa = programa
    acto.marca = marca
    acto.estado = estado
    acto.criterio = criterio
    acto.revision = revision
    acto.emisor = emisor
    acto.procede = marca == "procedente"
    acto.estado_previo = estado_previo
    acto.dictamen_previo = dictamen_previo
    acto.revision_previa = revision_previa
    acto.documento_estado = "pendiente"
    acto.documento_id = None
    acto.documento_ruta = ""
    acto.documento_huella = ""
    acto.origen = "acto"
    acto.revertido_en = None
    acto.actualizado_en = _ahora()
    db.flush()
    datos = acto_de(acto)
    _evento_nuevo(db, acto, tipo="emision", version=acto.version, operacion_id=operacion_id,
                  huella=huella, actor_id=actor_id, datos=datos)
    db.commit()
    return datos


def registrar_documento(db: Session, solicitud_id: int, *, operacion_id: str, documento_id: int,
                        ruta: str, huella: str, actor_id: int) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)
    acto = _acto(db, solicitud_id, bloquear=True)
    if acto is None or not acto.marca:
        raise Ausente("No existe dictamen jurídico para la solicitud")
    if acto.revertido_en is not None:
        raise Conflicto("El dictamen jurídico está revertido")
    if acto.documento_id not in (None, documento_id):
        raise Conflicto("El dictamen ya tiene otro documento confirmado")
    acto.documento_id = documento_id
    acto.documento_ruta = ruta
    acto.documento_huella = huella
    acto.documento_estado = "confirmado"
    acto.actualizado_en = _ahora()
    datos = acto_de(acto)
    _evento_nuevo(db, acto, tipo="documento", version=acto.version, operacion_id=operacion_id,
                  huella=huella, actor_id=actor_id, datos=datos)
    db.commit()
    return datos


def revertir(db: Session, solicitud_id: int, *, operacion_id: str, motivo: str, actor_id: int,
             huella: str, version: int) -> dict:
    evento = _evento(db, operacion_id)
    if evento is not None:
        return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)
    acto = _acto(db, solicitud_id, bloquear=True)
    if acto is None or not acto.marca:
        raise Ausente("No existe dictamen jurídico para la solicitud")
    if acto.revertido_en is not None:
        raise Conflicto("El dictamen jurídico ya está revertido")
    validar_version(int(acto.version or 0), version)
    acto.version = int(acto.version or 0) + 1
    acto.revertido_en = _ahora()
    acto.documento_estado = "revertido"
    acto.actualizado_en = _ahora()
    datos = {**acto_de(acto), "motivo": motivo}
    _evento_nuevo(db, acto, tipo="reversion", version=acto.version, operacion_id=operacion_id,
                  huella=huella, actor_id=actor_id, datos=datos)
    db.commit()
    return datos


def consultar(db: Session, solicitud_id: int) -> dict | None:
    acto = _acto(db, solicitud_id)
    return acto_de(acto) if acto is not None and acto.marca else None


def repetir(db: Session, operacion_id: str, *, solicitud_id: int, actor_id: int) -> dict | None:
    evento = _evento(db, operacion_id) if operacion_id else None
    if evento is None:
        return None
    return _repetir(evento, solicitud_id=solicitud_id, actor_id=actor_id)


def exportar(db: Session) -> list[dict]:
    filas = db.scalars(select(DictamenJuridico).order_by(DictamenJuridico.solicitud_id)).all()
    return [acto_de(fila) for fila in filas if fila.marca]


def _registro_valido(registro: dict) -> tuple[int, str, str]:
    if not isinstance(registro, dict):
        raise ValueError("El registro importado no es un objeto")
    solicitud_id = registro.get("solicitud_id")
    if isinstance(solicitud_id, bool) or not isinstance(solicitud_id, int) or solicitud_id <= 0:
        raise ValueError("El registro importado no tiene solicitud_id")
    marca = str(registro.get("marca") or "").strip().lower()
    if marca not in {"procedente", "no_procedente"}:
        raise ValueError(f"La solicitud {solicitud_id} no tiene una marca importable")
    huella = str(registro.get("huella") or "") or huella_registro(
        {k: v for k, v in registro.items() if k != "huella"}
    )
    return solicitud_id, marca, huella


def importar(db: Session, registros: list[dict], *, lote: str, actor_id: int = 0) -> dict:
    """Importa actos históricos sin pisar un acto vigente del nuevo escritor."""
    resumen = {"lote": lote, "total": len(registros), "importados": 0, "existentes": 0, "conflictos": []}
    for registro in registros:
        solicitud_id, marca, huella = _registro_valido(registro)
        operacion_id = f"migracion:{lote}:{solicitud_id}:{huella[:20]}"[:64]
        evento = _evento(db, operacion_id)
        if evento is not None:
            resumen["existentes"] += 1
            continue
        acto = _acto(db, solicitud_id, bloquear=True)
        if acto is not None and acto.marca and acto.revertido_en is None:
            ultimo = db.scalar(
                select(EventoDictamenJuridico)
                .where(EventoDictamenJuridico.dictamen_id == acto.id)
                .where(EventoDictamenJuridico.tipo == "importacion")
                .order_by(EventoDictamenJuridico.id.desc())
            )
            if acto.origen == "migracion" and ultimo is not None and ultimo.huella == huella:
                resumen["existentes"] += 1
            else:
                resumen["conflictos"].append({"solicitud_id": solicitud_id, "motivo": "Ya existe un acto distinto"})
            continue
        if acto is None:
            acto = DictamenJuridico(
                solicitud_id=solicitud_id, cuenta_id=actor_id, procede=marca == "procedente",
                creado_en=_ahora(), version=0,
            )
            db.add(acto)
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                resumen["conflictos"].append({"solicitud_id": solicitud_id, "motivo": "Alta concurrente"})
                continue
        acto.version = int(acto.version or 0) + 1
        acto.programa = str(registro.get("programa") or "")
        acto.marca = marca
        acto.estado = "dictaminada_juridico"
        acto.criterio = str(registro.get("criterio") or "Importado del escritor anterior")
        acto.revision = list(registro.get("revision") or [])
        acto.emisor = str(registro.get("emisor") or "")
        acto.procede = marca == "procedente"
        acto.estado_previo = "recibida"
        acto.dictamen_previo = ""
        acto.revision_previa = []
        acto.documento_estado = "confirmado" if registro.get("documento") else "historico_sin_documento"
        documento = registro.get("documento") or {}
        acto.documento_id = documento.get("id")
        acto.documento_ruta = str(documento.get("ruta") or "")
        acto.documento_huella = str(documento.get("sha256") or "")
        acto.origen = "migracion"
        acto.revertido_en = None
        acto.actualizado_en = _ahora()
        db.flush()
        _evento_nuevo(db, acto, tipo="importacion", version=acto.version, operacion_id=operacion_id,
                      huella=huella, actor_id=actor_id, datos=acto_de(acto))
        db.commit()
        resumen["importados"] += 1
    return resumen


def reconciliar(db: Session, registros: list[dict]) -> dict:
    """Compara el origen con los actos importados: identificadores, marcas, versiones y documentos."""
    diferencias = []
    origen = {}
    for registro in registros:
        solicitud_id, marca, huella = _registro_valido(registro)
        origen[solicitud_id] = (marca, huella, registro)
    destino = {fila.solicitud_id: fila for fila in db.scalars(select(DictamenJuridico)).all() if fila.marca}
    for solicitud_id, (marca, huella, registro) in sorted(origen.items()):
        fila = destino.get(solicitud_id)
        if fila is None:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Falta el acto en Dictaminación"})
            continue
        if fila.marca != marca:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": f"Marca {fila.marca} distinta de {marca}"})
        if fila.revertido_en is not None:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Acto revertido"})
            continue
        if len(_lista(fila.revision)) != len(registro.get("revision") or []):
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Conteo de revisión distinto"})
        documento = registro.get("documento") or {}
        if documento.get("id") and fila.documento_id and documento["id"] != fila.documento_id:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Documento distinto"})
        if documento.get("sha256") and fila.documento_huella and documento["sha256"] != fila.documento_huella:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Huella documental distinta"})
        evento = db.scalar(
            select(EventoDictamenJuridico)
            .where(EventoDictamenJuridico.dictamen_id == fila.id)
            .where(EventoDictamenJuridico.tipo == "importacion")
            .order_by(EventoDictamenJuridico.id.desc())
        )
        if evento is None or evento.huella != huella:
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Huella de origen distinta"})
    extra = sorted(set(destino) - set(origen))
    for solicitud_id in extra:
        if destino[solicitud_id].origen == "migracion":
            diferencias.append({"solicitud_id": solicitud_id, "motivo": "Acto importado sin origen"})
    return {
        "origen": len(origen),
        "destino": len(destino),
        "diferencias": diferencias,
        "cuadra": not diferencias,
    }


def revertir_importacion(db: Session, lote: str, *, operacion_id: str, actor_id: int = 0) -> dict:
    """Deshace únicamente los actos de un lote de importación intactos desde entonces."""
    evento = _evento(db, operacion_id)
    if evento is not None:
        return dict(evento.datos or {})
    prefijo = f"migracion:{lote}:"
    filas = db.scalars(
        select(DictamenJuridico).where(DictamenJuridico.origen == "migracion").order_by(DictamenJuridico.solicitud_id)
    ).all()
    revertidos = []
    primero = None
    for acto in filas:
        ultimo = db.scalar(
            select(EventoDictamenJuridico)
            .where(EventoDictamenJuridico.dictamen_id == acto.id)
            .order_by(EventoDictamenJuridico.id.desc())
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
    if primero is None:
        return datos
    db.add(
        EventoDictamenJuridico(
            dictamen_id=primero,
            solicitud_id=0,
            tipo="reversion-migracion",
            version=0,
            operacion_id=operacion_id,
            huella="",
            actor_id=actor_id,
            datos=datos,
            creado_en=_ahora(),
        )
    )
    db.commit()
    return datos
