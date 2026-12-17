"""Consecuencia de la verificación. El registro de la visita y del depósito corresponde al custodio."""

from dataclasses import dataclass
from decimal import Decimal
import math

from app.general.adhesion import PoliticaAdhesion


class ResultadoRegistrado(Exception):
    """La visita ya tiene decisión de cierre."""


@dataclass(frozen=True)
class Verificacion:
    programa: str
    resultado: str
    ya_registrado: bool
    causa: str
    acreditada: str
    asignada: Decimal | None
    avisados: list[Decimal]


def medida(texto: str) -> float:
    try:
        valor = float(texto.strip().replace(",", ""))
    except ValueError:
        raise ValueError("La superficie acreditada no es válida") from None
    if not math.isfinite(valor) or valor < 0:
        raise ValueError("La superficie acreditada no es válida")
    return valor


def resolver(visita: Verificacion, politica: PoliticaAdhesion) -> dict:
    if visita.resultado not in {"cumplio", "proporcional", "incumplimiento"}:
        raise ValueError("El resultado de la visita es cumplió, proporcional o incumplimiento")
    if visita.ya_registrado:
        raise ResultadoRegistrado("El resultado de la visita de cierre ya está registrado")
    if visita.resultado == "cumplio":
        return {"resultado": "cumplio", "acreditada": None, "reintegro": None}
    if visita.asignada is None or visita.asignada <= 0:
        raise ValueError("Falta la superficie asignada")
    if visita.resultado == "incumplimiento" and visita.causa not in {"reglas", "falsa", "desistimiento", "superficie"}:
        raise ValueError("La causa del reintegro no corresponde a la regla")
    pide_superficie = visita.resultado == "proporcional" or visita.causa == "superficie"
    acreditada = medida(visita.acreditada) if pide_superficie else None
    limite = float(visita.asignada) * 0.7
    if visita.resultado == "proporcional":
        if acreditada < limite or acreditada >= float(visita.asignada):
            raise ValueError("La parte proporcional va del 70 % y por debajo del 100 % de la superficie asignada")
        return {"resultado": "proporcional", "acreditada": acreditada, "reintegro": None}
    if visita.causa == "superficie" and acreditada >= limite:
        raise ValueError("Con el 70 % o más de la superficie asignada el resultado es la parte proporcional")
    total = sum(visita.avisados, Decimal(0))
    if total <= 0 and not politica.admite_especie:
        raise ValueError("No hay una ministración avisada para reintegrar")
    return {"resultado": "incumplimiento", "acreditada": acreditada, "reintegro": total.quantize(Decimal("0.01"))}
