"""Respuestas de decisiones previas a la transacción de expediente."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class PlanPago(BaseModel):
    referencia: int
    monto: Decimal | None
    porcentaje: int | None = Field(ge=0, le=100)
    inicial: Decimal | None
    segunda: Decimal | None
    estado_segunda: Literal["", "reintegro", "espera_primero", "espera_informe", "cubierta", "sin_oficio"]
    motivo: str
    texto: str
    requiere_segunda: bool


class Condiciones(BaseModel):
    referencia: int
    titulo: str
    plazo: str
    nota: str


class Resultado(BaseModel):
    resultado: Literal["cumplio", "proporcional", "incumplimiento"]
    acreditada: float | None
    reintegro: Decimal | None


class ImportePropuesto(BaseModel):
    referencia: int
    monto: float | None = Field(allow_inf_nan=False)
    detalle: str
    modalidad: str
