"""Casos de uso del acto jurídico: decisión, persistencia e importación."""

from sqlalchemy.orm import Session

from app.general.acto_juridico import (
    contexto,
    huella_emision,
    huella_registro,
    huella_reversion,
    marcas,
    validar_emision,
)
from app.general.dictamen import Revision, juridico
from app.infraestructura.persistencia import actos_juridicos as persistencia
from app.programas.dictamen import dictamen_de


def _operacion(explicita: str, huella: str) -> str:
    if explicita:
        return explicita[:64]
    return f"auto:{huella}"[:64]


def emitir(
    db: Session,
    *,
    datos_contexto: dict,
    procede: str,
    documentos: list[dict],
    emisor: str,
    actor: dict,
    operacion_id: str = "",
) -> dict:
    fila = contexto(datos_contexto)
    if operacion_id:
        previo = persistencia.repetir(
            db, operacion_id, solicitud_id=fila.solicitud_id, actor_id=actor["id"]
        )
        if previo is not None:
            return previo
    decision = juridico(Revision(fila.programa, fila.estado, procede), dictamen_de(fila.programa))
    final = validar_emision(
        fila,
        procede,
        marcas(documentos),
        actor["id"],
        criterio=decision["criterio"],
        error_documento=decision["error_documento"],
    )
    huella = huella_emision(fila, procede, marcas(documentos), emisor, actor["id"])
    return persistencia.emitir(
        db,
        solicitud_id=fila.solicitud_id,
        programa=fila.programa,
        version=fila.version,
        marca=final.marca,
        estado=final.estado,
        criterio=final.criterio,
        revision=final.revision,
        emisor=emisor.strip(),
        actor_id=actor["id"],
        operacion_id=_operacion(operacion_id, huella),
        huella=huella,
        estado_previo=fila.estado,
        dictamen_previo=fila.dictamen,
        revision_previa=list(fila.revision),
    )


def consultar(db: Session, solicitud_id: int) -> dict | None:
    return persistencia.consultar(db, solicitud_id)


def registrar_documento(
    db: Session,
    solicitud_id: int,
    *,
    documento_id: int,
    ruta: str,
    huella: str,
    actor: dict,
    operacion_id: str,
) -> dict:
    return persistencia.registrar_documento(
        db,
        solicitud_id,
        operacion_id=operacion_id,
        documento_id=documento_id,
        ruta=ruta,
        huella=huella,
        actor_id=actor["id"],
    )


def revertir(db: Session, solicitud_id: int, *, motivo: str, actor: dict, operacion_id: str = "") -> dict:
    actual = persistencia.consultar(db, solicitud_id)
    if actual is None:
        raise persistencia.Ausente("No existe dictamen jurídico para la solicitud")
    huella = huella_reversion(solicitud_id, motivo, actor["id"])
    return persistencia.revertir(
        db,
        solicitud_id,
        operacion_id=operacion_id or f"auto:{huella}:{actual['version']}"[:64],
        motivo=motivo,
        actor_id=actor["id"],
        huella=huella,
        version=actual["version"],
    )


def exportar(db: Session) -> dict:
    registros = persistencia.exportar(db)
    return {"servicio": "dictaminacion", "total": len(registros), "registros": registros}


def importar(db: Session, registros: list[dict], *, lote: str, actor: dict) -> dict:
    return persistencia.importar(db, registros, lote=lote, actor_id=actor["id"])


def reconciliar(db: Session, registros: list[dict]) -> dict:
    return persistencia.reconciliar(db, registros)


def revertir_importacion(db: Session, lote: str, *, actor: dict, operacion_id: str) -> dict:
    return persistencia.revertir_importacion(
        db, lote, operacion_id=operacion_id or f"reversion-migracion:{lote}", actor_id=actor["id"]
    )


def huella_de(registro: dict) -> str:
    return huella_registro(registro)
