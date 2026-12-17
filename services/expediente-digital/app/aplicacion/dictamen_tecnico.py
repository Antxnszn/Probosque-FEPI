"""Proyección materializada del acto técnico propiedad de Dictaminación."""

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.general.acceso import puede_ver
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.general.superficie import numero_superficie
from app.general.superficie_solicitud import resumen_superficie
from app.programas.rhf.postulacion import CONCEPTOS as CONCEPTOS_RHF
from app.infraestructura.documentos.acuse import pdf_de_lineas
from app.infraestructura.documentos.solicitudes import lineas_visita
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import DictamenTecnicoProyeccion, DocumentoSolicitud, Solicitud
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.solicitudes import carga, expedientes, marcar

SERVICIOS = {"orquestador", "dictaminacion"}
MARCAS = {"factible", "no_factible"}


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


def _documento(fila: Solicitud) -> DocumentoSolicitud | None:
    return next((item for item in fila.documentos if item.clase == "dictamen_tecnico"), None)


def _texto(valor) -> str | None:
    return str(valor) if valor is not None else None


def _visita_psa(fila: Solicitud) -> dict:
    datos = (fila.informe_visita or {}).get("datos") or {}
    if not isinstance(datos, dict):
        datos = {}
    coberturas: dict[str, str] = {}
    for clave in ("templado", "tropical", "semiarida"):
        valor = datos.get(f"psa_{clave}_cobertura")
        if valor in (None, "") and datos.get("zona_forestal") == clave:
            valor = datos.get("cobertura_forestal")
        if valor not in (None, ""):
            coberturas[clave] = str(valor)
    tramos = datos.get("tramos")
    if isinstance(tramos, list):
        for parte in tramos:
            if not isinstance(parte, dict):
                continue
            concepto = str(parte.get("concepto") or "")
            if concepto in ("templado", "tropical", "semiarida") and parte.get("cobertura") not in (None, ""):
                coberturas[concepto] = str(parte["cobertura"])
    return {
        "coberturas": coberturas,
        "cuenca_alta": str(datos.get("cuenca_alta") or ""),
        "cuenca_media": str(datos.get("cuenca_media") or ""),
    }


def contexto(db: Session, solicitud_id: int, quien: dict) -> dict:
    fila = _fila(db, solicitud_id, quien)
    resumen = resumen_superficie(fila)
    documento = _documento(fila)
    return {
        "solicitud_id": fila.id,
        "programa": fila.programa,
        "estado": fila.estado,
        "juridico": fila.dictamen_juridico or "",
        "version": int(fila.dictamen_tecnico_version or 0),
        "dictamen": fila.dictamen_tecnico or "",
        "declarada": _texto(resumen.get("declarada")),
        "comprobada": _texto(resumen.get("comprobada")),
        "cantidades": {
            clave: str((fila.datos_tecnicos or {}).get(clave) or "")
            for clave, _nombre in CONCEPTOS_RHF
        } if fila.programa == "RHF" else {},
        "visita": _visita_psa(fila) if fila.programa == "PSA" else {},
        "validacion_superficie": dict(fila.validacion_superficie or {}),
        "documento_id": documento.id if documento else None,
        "documento_ruta": documento.ruta if documento else "",
    }


def _superficie(valor: str) -> Decimal | None:
    if not (valor or "").strip():
        return None
    try:
        numero = Decimal(valor.strip().replace(",", "."))
    except (InvalidOperation, ValueError) as exc:
        raise DatoInvalido("La superficie factible debe ser un número finito no negativo") from exc
    if not numero.is_finite() or numero < 0:
        raise DatoInvalido("La superficie factible debe ser un número finito no negativo")
    return numero


def _proyeccion_de(fila: DictamenTecnicoProyeccion) -> dict:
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


def _por_operacion(db: Session, operacion_id: str) -> DictamenTecnicoProyeccion | None:
    return db.scalar(select(DictamenTecnicoProyeccion).where(DictamenTecnicoProyeccion.operacion_id == operacion_id))


def _por_solicitud(db: Session, solicitud_id: int) -> DictamenTecnicoProyeccion | None:
    return db.scalar(
        select(DictamenTecnicoProyeccion)
        .where(DictamenTecnicoProyeccion.solicitud_id == solicitud_id)
        .order_by(DictamenTecnicoProyeccion.id.desc())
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
        raise Conflicto("La solicitud ya tiene una proyección técnica vigente")
    if cuerpo["marca"] not in MARCAS:
        raise DatoInvalido("La marca es factible o no factible")
    if fila.estado != "dictaminada_juridico" or (fila.dictamen_juridico or "") != "procedente":
        raise Conflicto("Solo se dictamina en lo técnico una solicitud con dictamen jurídico procedente")
    if int(cuerpo["version"]) != int(fila.dictamen_tecnico_version or 0) + 1:
        raise Conflicto("La versión del dictamen técnico no continúa la del expediente")
    superficie = _superficie(cuerpo.get("superficie") or "")
    if cuerpo["marca"] == "factible" and superficie is None:
        raise DatoInvalido("Registra la superficie técnicamente factible")

    anteriores = [item for item in fila.documentos if item.clase == "dictamen_tecnico"]
    documento_previo = [
        {"nombre": d.nombre, "clase": d.clase, "titulo": d.titulo, "persona_id": d.persona_id,
         "subido_por": d.subido_por, "ruta": d.ruta}
        for d in anteriores
    ]
    for documento in anteriores:
        db.delete(documento)
    db.flush()

    conclusion = "Factible" if cuerpo["marca"] == "factible" else "No factible"
    gabinete = dict(cuerpo.get("gabinete") or {})
    if fila.programa == "PSA" and gabinete.get("puntuacion") is not None:
        conclusion = f"{conclusion}. Puntaje: {gabinete['puntuacion']}"
        if gabinete.get("monto"):
            conclusion = f"{conclusion}. Monto propuesto: {gabinete['monto']} pesos"
    informe = dict(fila.informe_visita or {})
    informe["tecnico"] = (fila.informe_visita or {}).get("tecnico") or ""
    justificacion = (cuerpo.get("justificacion") or "").strip()
    numero_justificado = numero_superficie(justificacion)
    detalle_justificacion = (
        f"Superficies excluidas: {numero_justificado} ha." if numero_justificado is not None else justificacion
    )
    relativo = f"dictamen-tecnico-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(
        pdf_de_lineas(
            lineas_visita(
                fila,
                informe,
                "Dictamen técnico",
                f"{conclusion}. Superficie factible: {superficie if superficie is not None else 'Sin superficie'} ha. {detalle_justificacion}".strip(),
                (cuerpo.get("emisor") or "").strip() or "Área técnica",
                "Área responsable del programa",
                "Este documento evalúa las condiciones del predio con el polígono de campo, la superficie comprobada y el diagnóstico de la delegación, y determina si la solicitud es factible.",
            )
        )
    )
    nuevo = DocumentoSolicitud(
        solicitud_id=fila.id, clase="dictamen_tecnico", nombre="Dictamen técnico.pdf",
        titulo="Dictamen técnico", subido_por=quien["id"] or None, ruta=relativo,
    )
    db.add(nuevo)
    db.flush()

    proyeccion = DictamenTecnicoProyeccion(
        solicitud_id=fila.id,
        operacion_id=cuerpo["operacion_id"],
        version=int(cuerpo["version"]),
        marca=cuerpo["marca"],
        estado=cuerpo["estado"],
        gabinete=dict(cuerpo.get("gabinete") or {}),
        superficie=str(superficie) if superficie is not None else "",
        justificacion=justificacion,
        fundamentacion=(cuerpo.get("fundamentacion") or "").strip(),
        excepciones=(cuerpo.get("excepciones") or "").strip(),
        emisor=(cuerpo.get("emisor") or "").strip(),
        responsable_id=int(cuerpo.get("responsable_id") or 0),
        estado_previo=fila.estado,
        dictamen_previo=fila.dictamen_tecnico or "",
        validacion_previa=dict(fila.validacion_superficie or {}),
        documento_previo=documento_previo or None,
        aplicado_en=_ahora(),
    )
    db.add(proyeccion)
    registro = dict(fila.validacion_superficie or {})
    registro["dictamen_superficie"] = {
        "superficie_factible": str(superficie) if superficie is not None else None,
        "justificacion": justificacion,
        "fundamentacion": proyeccion.fundamentacion,
        "excepciones": proyeccion.excepciones,
        "responsable_id": proyeccion.responsable_id,
        "fecha_dictamen": _ahora().isoformat(),
        **proyeccion.gabinete,
    }
    fila.validacion_superficie = registro
    fila.dictamen_tecnico = cuerpo["marca"]
    fila.estado = cuerpo["estado"]
    fila.dictamen_tecnico_version = int(cuerpo["version"])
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
        select(DictamenTecnicoProyeccion).where(
            DictamenTecnicoProyeccion.reversion_operacion_id == cuerpo["operacion_id"]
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
        raise Conflicto("No hay una proyección técnica vigente que revertir")
    if int(cuerpo["version"]) != int(fila.dictamen_tecnico_version or 0) + 1:
        raise Conflicto("La versión de la reversión no continúa la del expediente")
    for documento in [item for item in fila.documentos if item.clase == "dictamen_tecnico"]:
        db.delete(documento)
    db.flush()
    for previo in proyeccion.documento_previo or []:
        ruta = carpeta_solicitud(fila.id) / str(previo.get("ruta") or "")
        if previo.get("ruta") and ruta.exists():
            db.add(DocumentoSolicitud(solicitud_id=fila.id, **previo))
    fila.estado = proyeccion.estado_previo or "dictaminada_juridico"
    fila.dictamen_tecnico = proyeccion.dictamen_previo or ""
    fila.validacion_superficie = dict(proyeccion.validacion_previa or {})
    fila.dictamen_tecnico_version = int(cuerpo["version"])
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
    registros = []
    for fila in expedientes(db):
        if not (fila.dictamen_tecnico or "").strip():
            continue
        documento = _documento(fila)
        ruta = carpeta_solicitud(fila.id) / documento.ruta if documento else None
        registro = {
            "solicitud_id": fila.id,
            "programa": fila.programa,
            "estado_actual": fila.estado,
            "marca": fila.dictamen_tecnico,
            "version": int(fila.dictamen_tecnico_version or 0),
            "validacion_superficie": dict(fila.validacion_superficie or {}),
            "modificado_en": fila.modificado_en.isoformat() if fila.modificado_en else None,
            "documento": (
                {"id": documento.id, "nombre": documento.nombre, "ruta": documento.ruta, "sha256": _hash(ruta)}
                if documento else None
            ),
        }
        registro["huella"] = hashlib.sha256(
            json.dumps(registro, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        registros.append(registro)
    return {"servicio": "expediente-digital", "acto": "tecnico", "total": len(registros), "registros": registros}
