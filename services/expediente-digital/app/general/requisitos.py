"""Contrato de las políticas de postulación. Cada regla opera sobre los valores capturados."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal


def positivo(datos: dict, clave: str) -> bool:
    try:
        return float(datos.get(clave) or 0) > 0
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class Documento:
    clave: str
    nombre: str
    condicion: str
    obligatorio: bool = True
    pendiente: bool = False
    clase: str | None = None


@dataclass(frozen=True)
class Postulacion:
    nombre: str
    tecnicos: tuple[tuple[str, str], ...]
    campo: str | None
    tenencia: str = "Acreditación de propiedad o posesión"
    admite_previos: bool = False
    formatos: tuple[Documento, ...] = ()
    adicionales: Callable[[dict], tuple[Documento, ...]] | None = None
    campo_por_modalidad: Callable[[dict], str | None] | None = None
    limitar: Callable[[Decimal | None, Decimal | None], str | None] | None = None
    validar_convenio: Callable[[dict, Decimal | None], None] | None = None
    validar_datos: Callable[[dict], None] | None = None
    marcas: tuple[str, ...] = ()
    dependencias: tuple[tuple[str, str], ...] = ()
    variante_501: str = "A"
    titulo_501: str = "FO-PB-501 A. Solicitud única"
    celdas_501: tuple[tuple[int, int, tuple[str, ...]], ...] = ()

    def campo_declarado(self, datos: dict) -> str | None:
        return self.campo_por_modalidad(datos) if self.campo_por_modalidad else self.campo
