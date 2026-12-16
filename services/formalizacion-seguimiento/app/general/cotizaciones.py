"""Cuotas compartidas por la propuesta de lista y la ministración.

La propuesta conserva el recorrido con números binarios de ListasVista. La
ministración se calcula con Decimal y se redondea en el plan, una sola vez.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite


@dataclass(frozen=True)
class SolicitudCotizacion:
    referencia: int
    programa: str
    hectareas: float | None
    cantidades: dict[str, float]
    marcas: list[str]
    tiene_certificado: bool
    cuenca_alta: float | None
    cuenca_media: float | None

    def __post_init__(self):
        cantidades = (self.hectareas, self.cuenca_alta, self.cuenca_media, *self.cantidades.values())
        if any(v is not None and not isfinite(v) for v in cantidades):
            raise ValueError("Las cantidades deben ser finitas")


Numero = float | Decimal | int


@dataclass(frozen=True)
class Cotizacion:
    monto: Numero | None
    detalle: str
    modalidad: str = "N/A"

    def __post_init__(self):
        if isinstance(self.monto, float) and not isfinite(self.monto):
            raise ValueError("El importe de la propuesta no se puede representar")


@dataclass(frozen=True)
class Concepto:
    nombre: str
    superficie: Numero
    cuota: int


def modalidad(conceptos: list[tuple[str, bool]]) -> str:
    return ", ".join(nombre for nombre, aplica in conceptos if aplica) or "N/A"


def _cantidad(valor: Numero) -> str:
    redondeado = Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{redondeado:,.2f}".rstrip("0").rstrip(".")


def escalar(partes: list[Concepto], tope: Numero | None, sin_datos: str, etiqueta: str) -> Cotizacion:
    partes = [parte for parte in partes if parte.superficie > 0]
    if not partes:
        return Cotizacion(None, sin_datos, etiqueta)
    # El orden de suma y el factor son observables en el monto que se publica.
    suma = 0
    for parte in partes:
        suma += parte.superficie
    factor = tope / suma if tope is not None and tope < suma else 1
    monto = 0
    textos = []
    for parte in partes:
        ha = parte.superficie * factor
        monto += ha * parte.cuota
        nombre = (
            f"{parte.nombre} a ${parte.cuota:,}"
            if parte.cuota
            else f"{parte.nombre}, sin recurso en efectivo"
        )
        textos.append(f"{nombre}: {_cantidad(ha)} ha")
    return Cotizacion(monto, ". ".join(textos), etiqueta)
