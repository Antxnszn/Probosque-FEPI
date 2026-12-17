"""Conversión sin coerción de booleanos ni valores no representables."""

from decimal import Decimal, InvalidOperation
import math


def numero_superficie(valor):
    if valor is None or isinstance(valor, bool) or not str(valor).strip():
        return None
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, ValueError):
        return None
    if not numero.is_finite() or numero < 0:
        return None
    representable = float(numero)
    return numero if math.isfinite(representable) and (numero == 0 or representable > 0) else None


def superficie_asignada(fila):
    actual = (fila.validacion_superficie or {}).get("dictamen_superficie") or {}
    return numero_superficie(actual.get("superficie_asignada"))


def hectareas(fila):
    asignada = superficie_asignada(fila)
    if asignada is not None:
        return asignada
    actual = (fila.validacion_superficie or {}).get("dictamen_superficie") or {}
    return numero_superficie(actual.get("superficie_factible"))
