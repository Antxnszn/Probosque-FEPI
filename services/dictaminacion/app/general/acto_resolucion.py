"""Reglas del acto de resolución del Comité: contexto, validación y huella."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date

from app.general.listas import Par, Resolucion as Evaluacion, resolver


@dataclass(frozen=True)
class Contexto:
    solicitud_id: int
    programa: str
    resultado: str
    sesion: str
    acuerdo: str
    fecha: date
    motivo: str
    observaciones: str
    emisor: str
    estado: str
    juridico: str
    tecnico: str
    version: int


def _texto(valor, limite: int) -> str:
    texto = " ".join(str(valor or "").split())
    if len(texto) > limite:
        raise ValueError("El texto pasa del límite")
    return texto


def contexto(datos: dict) -> Contexto:
    if not isinstance(datos, dict):
        raise ValueError("La resolución no es válida")
    try:
        solicitud_id = int(datos.get("solicitud_id") or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("La resolución no indica la solicitud") from exc
    if solicitud_id <= 0:
        raise ValueError("La resolución no indica la solicitud")
    try:
        fecha = date.fromisoformat(str(datos.get("fecha") or ""))
    except ValueError as exc:
        raise ValueError("La fecha de la resolución no es válida") from exc
    return Contexto(
        solicitud_id=solicitud_id,
        programa=str(datos.get("programa") or "").strip().upper(),
        resultado=str(datos.get("resultado") or "").strip(),
        sesion=_texto(datos.get("sesion"), 120),
        acuerdo=_texto(datos.get("acuerdo"), 120),
        fecha=fecha,
        motivo=_texto(datos.get("motivo"), 4000),
        observaciones=_texto(datos.get("observaciones"), 4000),
        emisor=_texto(datos.get("emisor"), 200),
        estado=str(datos.get("estado") or "").strip(),
        juridico=str(datos.get("juridico") or "").strip(),
        tecnico=str(datos.get("tecnico") or "").strip(),
        version=int(datos.get("version") or 0),
    )


def validar(fila: Contexto) -> dict:
    if not fila.programa:
        raise ValueError("Falta el programa de la resolución")
    return resolver(
        Evaluacion(
            dictamenes=Par(fila.solicitud_id, fila.estado, fila.juridico, fila.tecnico),
            resultado=fila.resultado,
            sesion=fila.sesion,
            acuerdo=fila.acuerdo,
            motivada=bool(fila.motivo),
        )
    )


def huella(fila: Contexto, actor_id: int) -> str:
    datos = {
        "acto": "resolucion-comite",
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa,
        "resultado": fila.resultado,
        "sesion": fila.sesion,
        "acuerdo": fila.acuerdo,
        "fecha": fila.fecha.isoformat(),
        "motivo": fila.motivo,
        "observaciones": fila.observaciones,
        "version": fila.version,
        "actor_id": actor_id,
    }
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def huella_reversion(solicitud_id: int, motivo: str, actor_id: int, version: int) -> str:
    datos = {"acto": "reversion-resolucion", "solicitud_id": solicitud_id, "motivo": motivo,
             "actor_id": actor_id, "version": version}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def huella_publicacion(cuerpo: dict) -> str:
    datos = {
        "acto": "publicacion-resoluciones",
        "convocatoria_id": cuerpo.get("convocatoria_id"),
        "programa": str(cuerpo.get("programa") or "").upper(),
        "tipo": cuerpo.get("tipo"),
        "sesion": cuerpo.get("sesion"),
        "acuerdo": cuerpo.get("acuerdo"),
        "fecha": cuerpo.get("fecha"),
        "motivo": cuerpo.get("motivo"),
        "audiencia": bool(cuerpo.get("audiencia")),
        "renglones": [
            {
                "referencia": (fila or {}).get("dictamenes", {}).get("referencia"),
                "corte": (fila or {}).get("corte"),
            }
            for fila in cuerpo.get("renglones") or []
        ],
    }
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
