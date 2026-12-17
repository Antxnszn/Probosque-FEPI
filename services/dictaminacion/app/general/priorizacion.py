"""Preferencias observables en las propuestas de Lista. No completa datos faltantes."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite

from app.general.listas import Par

GRUPOS = {
    "mujeres_pueblos_indigenas": "mujeres y pueblos indígenas",
    "afromexicanas": "personas afromexicanas",
    "enfermedades_cronicas": "enfermedades crónico degenerativas",
    "victimas": "víctimas u ofendidas",
    "repatriadas": "personas repatriadas",
    "cuidadoras": "mujeres cuidadoras",
}


@dataclass(frozen=True)
class Candidatura:
    dictamenes: Par
    programa: str
    fecha: str
    grupo: str
    tiene_certificado: bool
    puntuacion: int | None
    cantidades: dict[str, float]
    visita: dict[str, str]
    hectareas: float | None
    monto: float | None
    detalle: str
    modalidad: str

    def __post_init__(self):
        valores = (self.monto, self.hectareas, *self.cantidades.values())
        if any(v is not None and not isfinite(v) for v in valores):
            raise ValueError("Los importes y las superficies deben ser finitos")

    @property
    def grupos(self) -> tuple[str, ...]:
        return tuple(g.strip() for g in self.grupo.split(",") if g.strip() not in {"", "ninguno"})

    @property
    def rango(self) -> int:
        return next((len(GRUPOS) - i for i, clave in enumerate(GRUPOS) if clave in self.grupos), 0)

    @property
    def texto_grupo(self) -> str:
        nombres = ", ".join(GRUPOS.get(g, g) for g in self.grupos)
        return f"grupo de {nombres}" if nombres else "sin grupo de preferencia"


@dataclass(frozen=True)
class Lugar:
    claves: tuple[float, ...]
    texto: str
    puntaje: int | None = None


@dataclass(frozen=True)
class Preferencia:
    lugar: Callable[[Candidatura], Lugar]
    minimo: float | None = None
    por_dia: bool = False
