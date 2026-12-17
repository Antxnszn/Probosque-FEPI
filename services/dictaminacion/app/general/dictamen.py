"""Criterios y transiciones previas a la emisión de documentos jurídicos y técnicos."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal


class Conflicto(Exception):
    """La decisión solicitada es incompatible con un acto previo."""


class Ausente(Exception):
    """El expediente solicitado no está disponible para esta operación."""


@dataclass(frozen=True)
class Revision:
    programa: str
    estado: str
    procede: str


@dataclass(frozen=True)
class Tecnica:
    programa: str
    estado: str
    juridico: str
    marca: str
    superficie: Decimal | None
    capturada: bool
    declarada: Decimal | None
    comprobada: Decimal | None
    justificada: bool
    puntuacion: str
    conceptos: str
    arbolada: Decimal | None
    arbolada_capturada: bool
    anp_federal: str
    aprovechamiento_permitido: str
    sobreposicion: str
    cantidades: str = ""
    visita: str = ""


@dataclass(frozen=True)
class PoliticaDictamen:
    criterio: str
    gabinete: Callable[[Tecnica, str], dict] | None = None


def puntuar(fila: Tecnica, _marca: str) -> dict:
    limpio = fila.puntuacion.strip()
    if not limpio.isdecimal() or int(limpio) > 100:
        raise ValueError("La puntuación de gabinete va de 0 a 100")
    return {"puntuacion": int(limpio)}


def juridico(fila: Revision, politica: PoliticaDictamen) -> dict:
    if fila.estado != "recibida":
        raise Conflicto("Solo se dictamina una solicitud ya recibida")
    marca = fila.procede.strip().lower()
    if marca not in {"procedente", "no_procedente"}:
        raise ValueError("La marca es procedente o no procedente")
    return {
        "marca": marca, "estado": "dictaminada_juridico", "criterio": politica.criterio,
        "error_documento": "Un dictamen procedente no lleva apartados marcados con tache" if marca == "procedente" else "",
    }


def tecnico(fila: Tecnica, politica: PoliticaDictamen) -> dict:
    if fila.estado != "dictaminada_juridico" or fila.juridico != "procedente":
        raise Conflicto("Solo se dictamina en lo técnico una solicitud con dictamen jurídico procedente")
    valor = fila.marca.strip().lower()
    if valor not in {"factible", "no_factible"}:
        raise ValueError("La marca es factible o no factible")
    superficie = fila.superficie
    if (fila.capturada and superficie is None) or (superficie is not None and superficie < 0):
        raise ValueError("La superficie factible debe ser un número finito no negativo")
    if valor == "factible" and superficie is None:
        raise ValueError("Registra la superficie técnicamente factible")
    if superficie is not None and fila.declarada is not None and superficie > fila.declarada:
        raise ValueError("La superficie factible no puede superar la solicitada")
    if superficie is not None and fila.comprobada is not None and superficie > fila.comprobada:
        raise ValueError("La superficie factible no puede superar la comprobada en campo")
    referencia = fila.comprobada if fila.comprobada is not None else fila.declarada
    if superficie is not None and referencia is not None and superficie < referencia and not fila.justificada:
        raise ValueError("Justifica las superficies excluidas o los ajustes")
    gabinete = politica.gabinete(fila, valor) if politica.gabinete else {}
    if fila.arbolada_capturada:
        if fila.arbolada is None or fila.arbolada < 0:
            raise ValueError("La superficie arbolada debe ser un número finito no negativo")
        gabinete["superficie_arbolada"] = str(fila.arbolada)
    for clave in ("anp_federal", "aprovechamiento_permitido", "sobreposicion"):
        texto = getattr(fila, clave).strip().lower()
        if texto:
            if texto not in {"si", "no"}:
                raise ValueError("La revisión de gabinete usa sí o no")
            gabinete[clave] = texto
    return {"marca": valor, "estado": "dictaminada_tecnico", "gabinete": gabinete,
            "superficie": str(superficie) if superficie is not None else None}
