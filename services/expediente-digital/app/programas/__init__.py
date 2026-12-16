"""Selección explícita para los contextos del expediente."""

from collections.abc import Mapping
from typing import TypeVar

from app.general.errores import DatoInvalido

T = TypeVar("T")


def seleccionar(politicas: Mapping[str, T], programa: str) -> T:
    if not isinstance(programa, str) or programa not in politicas:
        raise DatoInvalido("El programa no es uno de los cinco")
    return politicas[programa]
