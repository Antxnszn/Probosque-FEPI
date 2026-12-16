"""Catálogo de los cinco programas que admite una convocatoria individual."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Programa:
    clave: str
    nombre: str


CATALOGO = {
    p.clave: p for p in (
        Programa("CC", "Capturando Carbono"),
        Programa("PSA", "Pago por Servicios Ambientales Hidrológicos"),
        Programa("RHF", "Restauración Hidrológico-Forestal"),
        Programa("PS", "Plantaciones Sustentables"),
        Programa("MFS", "Manejo Forestal Sustentable"),
    )
}


class ConvocatoriaInvalida(ValueError):
    """Un dato de la convocatoria incumple las reglas de publicación."""


def programa_de(clave: str) -> Programa:
    try:
        return CATALOGO[clave]
    except KeyError as exc:
        raise ConvocatoriaInvalida("El programa no es uno de los cinco") from exc
