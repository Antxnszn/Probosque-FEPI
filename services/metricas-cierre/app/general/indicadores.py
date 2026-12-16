"""Proyección cuantitativa de una resolución. Sin identificadores personales ni acceso al expediente."""

import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Registro:
    referencia: int
    programa: str
    resultado: str
    superficies: list[str | None]
    avisados: list[str]
    marcas: list[str]
    inicial: dict
    mediciones: list[dict]

    @property
    def superficie(self) -> Decimal:
        # Factible, comprobada y geográfica con polígono, en ese orden.
        for valor in self.superficies:
            if valor is None:
                continue
            try:
                numero = Decimal(valor.strip())
            except InvalidOperation:
                continue
            if numero.is_finite() and numero > 0 and 0 < float(numero) < math.inf:
                return numero
        return Decimal(0)

    @property
    def monto(self) -> Decimal:
        total = Decimal(0)
        for valor in self.avisados:
            try:
                total += Decimal(valor)
            except InvalidOperation:
                continue
        return total

    def ultima(self, *claves: str) -> dict:
        # El adaptador ordena visitas por fecha e id, de la más reciente a la más antigua.
        for datos in (*self.mediciones, self.inicial):
            if any(datos.get(clave) not in (None, "", []) for clave in claves):
                return datos
        return {}


def numero(valor) -> float:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return 0.0
    if numero < 0 or numero != numero or numero == float("inf"):
        return 0.0
    return numero


def texto_cantidad(numero: float, unidad: str) -> str:
    return f"{numero:,.2f} {unidad}"


def texto_hectareas(numero: Decimal) -> str:
    texto = f"{numero:.4f}".rstrip("0").rstrip(".")
    return f"{texto or '0'} ha"


def dinero(numero: Decimal) -> str:
    return f"${numero:,.2f}"


def fila_padron(fila: Registro) -> dict:
    return {"referencia": fila.referencia, "hectareas": texto_hectareas(fila.superficie), "monto": dinero(fila.monto)}
