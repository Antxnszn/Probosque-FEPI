"""Proyecciones internas de lectura, sin identificación personal."""

from typing import Literal

from pydantic import BaseModel, Field


class Indicador(BaseModel):
    nombre: str
    valor: str


class Renglon(BaseModel):
    referencia: int
    hectareas: str
    monto: str


class Tablero(BaseModel):
    programa: str
    beneficiario: int = Field(ge=0)
    lista_espera: int = Field(ge=0)
    fuera: int = Field(ge=0)
    disponibles: list[Indicador]
    padron: list[Renglon]


class Pase(BaseModel):
    referencia: int
    resultado: Literal["", "cierre", "reintegro"]
