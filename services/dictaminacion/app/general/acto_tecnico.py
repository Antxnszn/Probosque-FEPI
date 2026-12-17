"""Invariantes del dictamen técnico transferido a Dictaminación."""

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import isfinite

from app.general.dictamen import PoliticaDictamen, Tecnica, tecnico


@dataclass(frozen=True)
class Contexto:
    solicitud_id: int
    programa: str
    estado: str
    juridico: str
    version: int
    dictamen: str
    declarada: Decimal | None
    comprobada: Decimal | None
    cantidades: str = ""
    visita: str = ""


@dataclass(frozen=True)
class Entrada:
    marca: str
    superficie: str
    justificacion: str
    fundamentacion: str
    excepciones: str
    arbolada: str
    anp_federal: str
    aprovechamiento: str
    sobreposicion: str
    puntuacion: str
    conceptos: str
    emisor: str


@dataclass(frozen=True)
class Final:
    marca: str
    estado: str
    gabinete: dict
    superficie: str | None


def _json(valor) -> str:
    if not isinstance(valor, dict) or not valor:
        return ""
    return json.dumps(valor, sort_keys=True, ensure_ascii=False)


def _cantidades(valor) -> str:
    if not isinstance(valor, dict) or not valor:
        return ""
    return json.dumps({str(clave): str(numero) for clave, numero in valor.items()}, sort_keys=True, ensure_ascii=False)


def decimal(valor) -> Decimal | None:
    if valor is None or str(valor).strip() == "":
        return None
    try:
        numero = Decimal(str(valor).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        return None
    return numero if numero.is_finite() else None


def contexto(datos: dict) -> Contexto:
    if not isinstance(datos, dict):
        raise ValueError("El contexto del expediente no es válido")
    return Contexto(
        solicitud_id=int(datos.get("solicitud_id") or 0),
        programa=str(datos.get("programa") or "").strip().upper(),
        estado=str(datos.get("estado") or "").strip(),
        juridico=str(datos.get("juridico") or "").strip(),
        version=int(datos.get("version") or 0),
        dictamen=str(datos.get("dictamen") or "").strip(),
        declarada=decimal(datos.get("declarada")),
        comprobada=decimal(datos.get("comprobada")),
        cantidades=_cantidades(datos.get("cantidades")),
        visita=_json(datos.get("visita")),
    )


def entrada(datos: dict) -> Entrada:
    if not isinstance(datos, dict):
        raise ValueError("Los datos del dictamen técnico no son válidos")
    return Entrada(
        marca=str(datos.get("marca") or ""),
        superficie=str(datos.get("superficie_factible") or ""),
        justificacion=str(datos.get("justificacion_superficie") or ""),
        fundamentacion=str(datos.get("fundamentacion") or ""),
        excepciones=str(datos.get("excepciones") or ""),
        arbolada=str(datos.get("superficie_arbolada") or ""),
        anp_federal=str(datos.get("anp_federal") or ""),
        aprovechamiento=str(datos.get("aprovechamiento_permitido") or ""),
        sobreposicion=str(datos.get("sobreposicion_gabinete") or ""),
        puntuacion=str(datos.get("puntuacion") or ""),
        conceptos=str(datos.get("conceptos") or ""),
        emisor=str(datos.get("emisor") or ""),
    )


def validar(fila: Contexto, datos: Entrada, politica: PoliticaDictamen) -> Final:
    superficie = decimal(datos.superficie)
    if datos.superficie.strip() and superficie is None:
        raise ValueError("La superficie factible debe ser un número finito no negativo")
    arbolada = decimal(datos.arbolada)
    if datos.arbolada.strip() and (arbolada is None or not isfinite(float(arbolada))):
        raise ValueError("La superficie arbolada debe ser un número finito no negativo")
    decision = tecnico(
        Tecnica(
            programa=fila.programa,
            estado=fila.estado,
            juridico=fila.juridico,
            marca=datos.marca,
            superficie=superficie,
            capturada=bool(datos.superficie.strip()),
            declarada=fila.declarada,
            comprobada=fila.comprobada,
            justificada=bool(datos.justificacion.strip()),
            puntuacion=datos.puntuacion,
            conceptos=datos.conceptos,
            arbolada=arbolada,
            arbolada_capturada=bool(datos.arbolada.strip()),
            anp_federal=datos.anp_federal,
            aprovechamiento_permitido=datos.aprovechamiento,
            sobreposicion=datos.sobreposicion,
            cantidades=fila.cantidades,
            visita=fila.visita,
        ),
        politica,
    )
    return Final(
        marca=decision["marca"],
        estado=decision["estado"],
        gabinete=decision["gabinete"],
        superficie=decision["superficie"],
    )


def huella(fila: Contexto, datos: Entrada, actor_id: int) -> str:
    contenido = {
        "acto": "dictamen-tecnico",
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa,
        "estado": fila.estado,
        "juridico": fila.juridico,
        "version": fila.version,
        "actor_id": actor_id,
        "entrada": {
            "marca": datos.marca.strip().lower(),
            "superficie": datos.superficie.strip(),
            "justificacion": datos.justificacion.strip(),
            "fundamentacion": datos.fundamentacion.strip(),
            "excepciones": datos.excepciones.strip(),
            "arbolada": datos.arbolada.strip(),
            "anp_federal": datos.anp_federal.strip().lower(),
            "aprovechamiento": datos.aprovechamiento.strip().lower(),
            "sobreposicion": datos.sobreposicion.strip().lower(),
            "puntuacion": datos.puntuacion.strip(),
            "conceptos": datos.conceptos.strip(),
        },
    }
    return hashlib.sha256(json.dumps(contenido, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
