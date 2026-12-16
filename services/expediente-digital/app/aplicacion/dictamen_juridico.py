"""Proyección materializada del acto jurídico propiedad de Dictaminación.

Este módulo no decide la marca ni el estado. Valida que el acto confirmado
corresponda a los documentos custodiados, genera el FO-PB-505 y mantiene la
copia de lectura que usa el resto del expediente. La reversión restaura el
estado anterior y es idempotente por operación.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.aplicacion.revision import ids_juridicos, revision_juridica
from app.contratos.solicitudes import MarcaDocumento
from app.general.acceso import puede_ver
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.infraestructura.documentos.acuse import pdf_de_lineas
from app.infraestructura.documentos.solicitudes import lineas_dictamen
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import DictamenJuridicoProyeccion, DocumentoSolicitud, Solicitud
from app.infraestructura.persistencia.nombres import titulo_de, uniformar_nombres
from app.infraestructura.persistencia.solicitudes import carga, expedientes, marcar

SERVICIOS = {"orquestador", "dictaminacion"}
MARCAS = {"procedente", "no_procedente"}


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _fila(db: Session, solicitud_id: int, quien: dict) -> Solicitud:
    fila = carga(db, solicitud_id)
    if fila is None:
        raise NoEncontrado("La solicitud no existe")
    if quien["clase"] == "servicio":
        if quien["puesto"] not in SERVICIOS:
            raise NoEncontrado("La solicitud no existe")
    elif not puede_ver(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    return fila


def _documento_dictamen(fila: Solicitud) -> DocumentoSolicitud | None:
    return next((documento for documento in fila.documentos if documento.clase == "fo_pb_505"), None)


def _documentos_legales(fila: Solicitud) -> list[dict]:
    ids = ids_juridicos(fila)
    personas = {persona.id: persona for persona in fila.personas}
    versiones = {
        item.get("archivo_id"): int((item.get("borrador") or {}).get("version", 0))
        for item in (fila.revision_juridica or [])
        if isinstance(item, dict)
    }
    return [
        {
            "archivo_id": documento.id,
            "titulo": documento.titulo or titulo_de(documento, personas),
            "version": versiones.get(documento.id, 0),
        }
        for documento in fila.documentos
        if documento.id in ids
    ]


def contexto(db: Session, solicitud_id: int, quien: dict) -> dict:
    """Fotografía de solo lectura que recibe el propietario del acto."""
    fila = _fila(db, solicitud_id, quien)
    documento = _documento_dictamen(fila)
    return {
        "solicitud_id": fila.id,
        "programa": fila.programa,
        "estado": fila.estado,
        "version": int(fila.dictamen_version or 0),
        "dictamen": fila.dictamen_juridico or "",
        "revision": list(fila.revision_juridica or []),
        "documentos": _documentos_legales(fila),
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante or "",
        "documento_id": documento.id if documento else None,
        "documento_ruta": documento.ruta if documento else "",
    }


def _validar(cuerpo: dict, fila: Solicitud) -> None:
    if cuerpo["marca"] not in MARCAS:
        raise DatoInvalido("La marca es procedente o no procedente")
    if cuerpo["estado"] != "dictaminada_juridico":
        raise DatoInvalido("El estado del acto no corresponde al dictamen jurídico")
    if fila.estado != "recibida":
        raise Conflicto("Solo se dictamina una solicitud ya recibida")
    if int(cuerpo["version"]) != int(fila.dictamen_version or 0) + 1:
        raise Conflicto("La versión del dictamen no continúa la del expediente")
    revision = cuerpo.get("revision") or []
    marcas = [
        MarcaDocumento(
            archivo_id=int(item.get("archivo_id") or 0),
            correcto=bool(item.get("correcto")),
            nota=str(item.get("nota") or ""),
            nota_subsanacion=str(item.get("nota_subsanacion") or ""),
        )
        for item in revision
    ]
    revisadas = revision_juridica(fila, marcas, "")
    por_id = {item.get("archivo_id"): item for item in revision}
    for revisada in revisadas:
        guardada = por_id.get(revisada["archivo_id"])
        if (
            guardada is None
            or bool(guardada.get("correcto")) != revisada["correcto"]
            or str(guardada.get("nota") or "").strip() != revisada["nota"]
        ):
            raise DatoInvalido("La revisión jurídica no corresponde a los documentos del expediente")
    if cuerpo["marca"] == "procedente" and any(not item.get("correcto") for item in revision):
        raise DatoInvalido("Un dictamen procedente no lleva apartados marcados con tache")


def _proyeccion_de(fila: DictamenJuridicoProyeccion) -> dict:
    return {
        "solicitud_id": fila.solicitud_id,
        "operacion_id": fila.operacion_id,
        "version": fila.version,
        "marca": fila.marca,
        "estado": fila.estado,
        "documento_id": fila.documento_id,
        "documento_ruta": fila.documento_ruta,
        "documento_huella": fila.documento_huella,
        "aplicado_en": fila.aplicado_en.isoformat() if fila.aplicado_en else None,
        "revertido_en": fila.revertido_en.isoformat() if fila.revertido_en else None,
    }


def _por_operacion(db: Session, operacion_id: str) -> DictamenJuridicoProyeccion | None:
    return db.scalar(
        select(DictamenJuridicoProyeccion).where(DictamenJuridicoProyeccion.operacion_id == operacion_id)
    )


def _por_solicitud(db: Session, solicitud_id: int) -> DictamenJuridicoProyeccion | None:
    return db.scalar(
        select(DictamenJuridicoProyeccion)
        .where(DictamenJuridicoProyeccion.solicitud_id == solicitud_id)
        .order_by(DictamenJuridicoProyeccion.id.desc())
    )


def aplicar(db: Session, solicitud_id: int, cuerpo: dict, quien: dict) -> tuple[Solicitud, dict]:
    previa = _por_operacion(db, cuerpo["operacion_id"])
    if previa is not None:
        if previa.solicitud_id != solicitud_id:
            raise Conflicto("La operación ya se aplicó a otro expediente")
        return carga(db, solicitud_id), _proyeccion_de(previa)
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = carga(db, solicitud_id)
    if fila is None:
        raise NoEncontrado("La solicitud no existe")
    activa = _por_solicitud(db, solicitud_id)
    if activa is not None and activa.revertido_en is None:
        raise Conflicto("La solicitud ya tiene una proyección de dictamen vigente")
    _validar(cuerpo, fila)

    anteriores = [documento for documento in fila.documentos if documento.clase == "fo_pb_505"]
    documento_previo = [
        {
            "nombre": documento.nombre,
            "clase": documento.clase,
            "titulo": documento.titulo,
            "persona_id": documento.persona_id,
            "subido_por": documento.subido_por,
            "ruta": documento.ruta,
        }
        for documento in anteriores
    ]
    for documento in anteriores:
        db.delete(documento)
    db.flush()

    relativo = f"dictamen-juridico-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(
        pdf_de_lineas(
            lineas_dictamen(
                fila,
                cuerpo.get("revision") or [],
                cuerpo["marca"],
                (cuerpo.get("emisor") or "").strip(),
                cuerpo.get("criterio") or "",
            )
        )
    )
    nuevo = DocumentoSolicitud(
        solicitud_id=fila.id,
        clase="fo_pb_505",
        nombre="Dictamen jurídico.pdf",
        titulo="Dictamen jurídico",
        subido_por=quien["id"] or None,
        ruta=relativo,
    )
    db.add(nuevo)
    db.flush()

    proyeccion = DictamenJuridicoProyeccion(
        solicitud_id=fila.id,
        operacion_id=cuerpo["operacion_id"],
        version=int(cuerpo["version"]),
        marca=cuerpo["marca"],
        estado=cuerpo["estado"],
        revision=list(cuerpo.get("revision") or []),
        criterio=cuerpo.get("criterio") or "",
        emisor=(cuerpo.get("emisor") or "").strip(),
        documento_id=nuevo.id,
        documento_ruta="",
        documento_huella="",
        estado_previo=fila.estado,
        dictamen_previo=fila.dictamen_juridico or "",
        revision_previa=list(fila.revision_juridica or []),
        criterio_previo="",
        emisor_previo="",
        documento_previo=documento_previo or None,
        aplicado_en=_ahora(),
    )
    db.add(proyeccion)
    fila.estado = cuerpo["estado"]
    fila.dictamen_juridico = cuerpo["marca"]
    fila.revision_juridica = list(cuerpo.get("revision") or [])
    fila.dictamen_version = int(cuerpo["version"])
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    proyeccion.documento_id = nuevo.id
    proyeccion.documento_ruta = nuevo.ruta
    proyeccion.documento_huella = _hash(carpeta_solicitud(fila.id) / nuevo.ruta)
    db.commit()
    return carga(db, fila.id), _proyeccion_de(proyeccion)


def revertir(db: Session, solicitud_id: int, cuerpo: dict, quien: dict) -> tuple[Solicitud, dict]:
    repetida = db.scalar(
        select(DictamenJuridicoProyeccion).where(
            DictamenJuridicoProyeccion.reversion_operacion_id == cuerpo["operacion_id"]
        )
    )
    if repetida is not None:
        if repetida.solicitud_id != solicitud_id:
            raise Conflicto("La operación ya se aplicó a otro expediente")
        return carga(db, solicitud_id), _proyeccion_de(repetida)
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = carga(db, solicitud_id)
    if fila is None:
        raise NoEncontrado("La solicitud no existe")
    proyeccion = _por_solicitud(db, solicitud_id)
    if proyeccion is None or proyeccion.revertido_en is not None:
        raise Conflicto("No hay una proyección vigente que revertir")
    if int(cuerpo["version"]) != int(fila.dictamen_version or 0) + 1:
        raise Conflicto("La versión de la reversión no continúa la del expediente")

    for documento in [item for item in fila.documentos if item.clase == "fo_pb_505"]:
        db.delete(documento)
    db.flush()
    for previo in proyeccion.documento_previo or []:
        ruta = carpeta_solicitud(fila.id) / str(previo.get("ruta") or "")
        if previo.get("ruta") and ruta.exists():
            db.add(DocumentoSolicitud(solicitud_id=fila.id, **previo))
    fila.estado = proyeccion.estado_previo or "recibida"
    fila.dictamen_juridico = proyeccion.dictamen_previo or ""
    fila.revision_juridica = list(proyeccion.revision_previa or [])
    fila.dictamen_version = int(cuerpo["version"])
    proyeccion.revertido_en = _ahora()
    proyeccion.reversion_operacion_id = cuerpo["operacion_id"]
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return carga(db, fila.id), _proyeccion_de(proyeccion)


def _hash(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest() if ruta.exists() else ""


def exportar(db: Session) -> dict:
    """Exportación de solo lectura del histórico jurídico del escritor anterior."""
    registros = []
    for fila in expedientes(db):
        if not (fila.dictamen_juridico or "").strip():
            continue
        documento = _documento_dictamen(fila)
        ruta = carpeta_solicitud(fila.id) / documento.ruta if documento else None
        registro = {
            "solicitud_id": fila.id,
            "programa": fila.programa,
            "folio": fila.folio or "",
            "nombre_solicitante": fila.nombre_solicitante or "",
            "estado_actual": fila.estado,
            "marca": fila.dictamen_juridico,
            "revision": list(fila.revision_juridica or []),
            "version": int(fila.dictamen_version or 0),
            "modificado_en": fila.modificado_en.isoformat() if fila.modificado_en else None,
            "documento": (
                {
                    "id": documento.id,
                    "nombre": documento.nombre,
                    "ruta": documento.ruta,
                    "sha256": _hash(ruta),
                }
                if documento
                else None
            ),
        }
        registro["huella"] = hashlib.sha256(
            json.dumps(registro, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        registros.append(registro)
    return {"servicio": "expediente-digital", "total": len(registros), "registros": registros}
