"""Lectura de los números de visita y la presentación de cantidades en las listas."""

from decimal import ROUND_HALF_UP, Decimal
from math import isfinite


def numero(valor: str | None) -> float | None:
    if not valor or not valor.strip():
        return None
    try:
        n = float(valor.replace(",", "."))
    except ValueError:
        return None
    return n if isfinite(n) else None


def cantidad(valor: float, *, redondear: bool = False) -> str:
    if redondear:
        valor = Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{valor:,.2f}".rstrip("0").rstrip(".")
    return str(int(valor)) if valor == int(valor) else str(valor)
