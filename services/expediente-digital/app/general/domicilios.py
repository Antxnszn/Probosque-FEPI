"""Validación del domicilio de una persona contra el catálogo postal.

La consulta del catálogo se recibe como función para que el dominio no dependa
de la infraestructura. Si no hay catálogo disponible solo se valida el formato.
"""

import re
import unicodedata
from collections.abc import Callable

from app.general.errores import DatoInvalido

PATRON = re.compile(r"\d{5}")
MENSAJE_CODIGO_INEXISTENTE = "El código postal no existe"


def normalizar(texto: str) -> str:
    limpio = " ".join(str(texto or "").split()).casefold()
    return "".join(c for c in unicodedata.normalize("NFD", limpio) if unicodedata.category(c) != "Mn")


def validar_codigo_postal(
    codigo: str,
    estado: str = "",
    municipio: str = "",
    colonia: str = "",
    consulta: Callable[[str], list | None] | None = None,
) -> None:
    codigo = (codigo or "").strip()
    if not PATRON.fullmatch(codigo):
        raise DatoInvalido("El código postal lleva 5 dígitos")
    if consulta is None:
        return
    asentamientos = consulta(codigo)
    if asentamientos is None:
        return
    if not asentamientos:
        raise DatoInvalido(MENSAJE_CODIGO_INEXISTENTE)
    estados = {normalizar(item.estado) for item in asentamientos}
    municipios = {normalizar(item.municipio) for item in asentamientos}
    nombres = {normalizar(item.nombre) for item in asentamientos}
    if (estado or "").strip() and normalizar(estado) not in estados:
        raise DatoInvalido("La entidad no corresponde al código postal")
    if (municipio or "").strip() and normalizar(municipio) not in municipios:
        raise DatoInvalido("El municipio no corresponde al código postal")
    if (colonia or "").strip() and normalizar(colonia) not in nombres:
        raise DatoInvalido("La colonia no corresponde al código postal")


def validar_personas(personas, consulta: Callable[[str], list | None] | None = None) -> None:
    """Valida cada domicilio capturado; los campos vacíos no se inventan."""
    for persona in personas:
        codigo = str(getattr(persona, "codigo_postal", "") or "").strip()
        if not codigo:
            continue
        validar_codigo_postal(
            codigo,
            str(getattr(persona, "entidad_domicilio", "") or ""),
            str(getattr(persona, "municipio_domicilio", "") or ""),
            str(getattr(persona, "colonia", "") or ""),
            consulta,
        )
