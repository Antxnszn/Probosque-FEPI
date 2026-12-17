"""Acta de sesión del Comité: hechos, quórum y votación."""

import hashlib
import json
from dataclasses import dataclass

from app.general.comite import Asiento, Comite, Sesion, asistencia


@dataclass(frozen=True)
class Contexto:
    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    asientos: tuple[dict, ...]
    version: int


@dataclass(frozen=True)
class Final:
    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    asientos: list[dict]
    evaluacion: dict


def contexto(datos: dict) -> Contexto:
    if not isinstance(datos, dict):
        raise ValueError("El acta de sesión no es válida")
    asientos = []
    for item in datos.get("asientos") or []:
        if not isinstance(item, dict):
            raise ValueError("El acta de sesión no es válida")
        asientos.append(
            {
                "id": str(item.get("id") or "").strip(),
                "presencia": str(item.get("presencia") or "").strip(),
                "voto": str(item.get("voto") or "").strip(),
            }
        )
    return Contexto(
        programa=str(datos.get("programa") or "").strip().upper(),
        sesion=str(datos.get("sesion") or "").strip(),
        acuerdo=str(datos.get("acuerdo") or "").strip(),
        fecha=str(datos.get("fecha") or "").strip(),
        asientos=tuple(asientos),
        version=int(datos.get("version") or 0),
    )


def validar(fila: Contexto, politica: Comite) -> Final:
    if not fila.programa:
        raise ValueError("Falta el programa de la sesión")
    sesion = Sesion(
        programa=fila.programa,
        sesion=fila.sesion,
        acuerdo=fila.acuerdo,
        fecha=fila.fecha,
        asientos=[Asiento(**item) for item in fila.asientos],
    )
    evaluacion = asistencia(sesion, politica)
    return Final(
        programa=fila.programa,
        sesion=fila.sesion,
        acuerdo=fila.acuerdo,
        fecha=fila.fecha,
        asientos=list(fila.asientos),
        evaluacion=evaluacion,
    )


def huella(fila: Contexto, actor_id: int) -> str:
    datos = {
        "acto": "sesion-comite",
        "programa": fila.programa,
        "sesion": fila.sesion,
        "acuerdo": fila.acuerdo,
        "fecha": fila.fecha,
        "asientos": sorted(fila.asientos, key=lambda item: item["id"]),
        "version": fila.version,
        "actor_id": actor_id,
    }
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
