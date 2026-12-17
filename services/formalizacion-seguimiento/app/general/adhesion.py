"""Reglas de firma del instrumento y de sus compromisos."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ConsultaAdhesion:
    referencia: int
    programa: str
    publicacion: str
    hectareas: Decimal | None
    navidad: bool
    instrumento: str


@dataclass(frozen=True)
class PoliticaAdhesion:
    plazo: str
    nota: Callable[[ConsultaAdhesion], str] | None = None
    convenio: bool = False
    admite_especie: bool = False

    def evaluar(self, fila: ConsultaAdhesion) -> dict:
        if self.convenio and fila.instrumento not in {"adhesion", "convenio"}:
            raise ValueError("El instrumento es contrato de adhesión o convenio de concertación")
        convenio = self.convenio and fila.instrumento == "convenio"
        plazo = self.plazo.format(fecha=fila.publicacion) if fila.publicacion or "{fecha}" not in self.plazo else ""
        return {
            "referencia": fila.referencia, "plazo": plazo,
            "nota": self.nota(fila) if self.nota else "",
            "titulo": "Convenio de concertación" if convenio else "Contrato de adhesión",
        }


def renglones(textos: list[str]) -> list[str]:
    limpios = [texto.strip() for texto in textos if texto.strip()]
    if not limpios or len(limpios) > 30 or any(len(texto) > 240 for texto in limpios):
        raise ValueError("Escribe al menos un compromiso, de hasta 240 caracteres")
    return limpios
