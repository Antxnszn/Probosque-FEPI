"""Transiciones admitidas por el estado de una convocatoria."""

from app.general.errores import Conflicto


def es_borrador(estado: str) -> bool:
    return estado == "borrador"


def exigir_borrador(estado: str) -> None:
    if not es_borrador(estado):
        raise Conflicto("Una convocatoria publicada ya no se edita")


def exigir_eliminable(estado: str) -> None:
    if not es_borrador(estado):
        raise Conflicto("Una convocatoria publicada se conserva")


def exigir_publicada(estado: str) -> None:
    if estado != "publicada":
        raise Conflicto("La convocatoria todavía no está publicada")
