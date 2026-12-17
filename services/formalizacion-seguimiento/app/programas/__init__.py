"""Selección de políticas para el programa acreditado por el expediente."""

from collections.abc import Mapping
from typing import TypeVar

T = TypeVar("T")


def seleccionar(politicas: Mapping[str, T], programa: str) -> T:
    if programa not in politicas:
        raise ValueError("El programa no es uno de los cinco")
    return politicas[programa]
