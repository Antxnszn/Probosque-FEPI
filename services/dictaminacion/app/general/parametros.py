"""Lectura informativa de parámetros de campo y gabinete. No emite el dictamen."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.general.numeros import cantidad, numero

Tono = Literal["cumple", "no_cumple", "registra", "no_aplica", "prioridad"]
ETIQUETAS = {
    "cumple": "Cumple",
    "no_cumple": "No cumple",
    "registra": "Se registra",
    "no_aplica": "No aplica",
    "prioridad": "Prioridad",
}
ANIOS = ("2023", "2024", "2025")


@dataclass(frozen=True)
class LimitesPredio:
    predio: float
    poligono: float


@dataclass(frozen=True)
class Contexto:
    referencia: int
    programa: str
    tipo: str
    declaracion: dict[str, str]
    medicion: dict[str, str]
    certificado: bool
    limites: LimitesPredio | None = None

    def declarado(self, clave: str) -> float | None:
        return numero(self.declaracion.get(clave))

    def superficie(self, clave: str) -> float:
        return self.declarado(clave) or 0

    def suma(self, claves) -> float:
        # Mantiene el orden y la aritmética de las adiciones en la captura.
        total = 0
        for clave in claves:
            total += self.superficie(clave)
        return total

    def anios(self, concepto: str):
        for anio in ANIOS:
            hectareas = self.superficie(f"{concepto}_{anio}")
            if hectareas > 0:
                yield anio, cantidad(hectareas)

    def sobrevivencia(self, prefijo: str, anio: str) -> float | None:
        return numero(
            self.medicion.get(f"{prefijo}_{anio}_sobrevivencia", self.medicion.get("sobrevivencia"))
        )

    def seleccion(self, clave: str, opciones) -> list[str]:
        if clave not in self.medicion:
            zona = self.medicion.get("zona_forestal", "")
            return [zona] if zona in opciones else []
        return [v.strip() for v in self.medicion[clave].split(",") if v.strip() in opciones]


@dataclass(frozen=True)
class Parametro:
    parametro: str
    medido: str
    umbral: str
    tono: Tono
    etiqueta: str


Evaluador = Callable[[Contexto], list[Parametro]]


def fila(titulo: str, medido: str, umbral: str, tono: Tono, etiqueta: str = "") -> Parametro:
    return Parametro(titulo, medido, umbral, tono, etiqueta or ETIQUETAS[tono])


def pendiente(titulo: str, umbral: str) -> Parametro:
    return fila(titulo, "Sin registrar", umbral, "no_aplica", "Sin registrar")


def estado(cumple: bool) -> Tono:
    return "cumple" if cumple else "no_cumple"


def medida(
    titulo: str,
    valor: float | None,
    unidad: str,
    umbral: str,
    validar: Callable[[float], bool],
    aprobado: Tono = "cumple",
) -> Parametro:
    if valor is None:
        return pendiente(titulo, umbral)
    return fila(titulo, f"{cantidad(valor)} {unidad}", umbral, aprobado if validar(valor) else "no_cumple")


def marca(titulo: str, valor: str | None, umbral: str, *, excluir: bool = False) -> Parametro:
    if valor not in ("si", "no"):
        return pendiente(titulo, umbral)
    return fila(
        titulo, "Sí" if valor == "si" else "No", umbral, estado(valor == "no") if excluir else "registra"
    )


def incendio(ctx: Contexto) -> Parametro:
    return marca(
        "Incendio",
        ctx.medicion.get("incendio"),
        "Inelegible si hubo incendio esta temporada o la anterior",
        excluir=True,
    )
