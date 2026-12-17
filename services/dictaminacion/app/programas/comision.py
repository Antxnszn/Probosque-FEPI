"""Comisión de Verificación Técnica por programa.

Solo PSAHEM tiene Comisión acreditada: es la del FIPASAHEM, conforme al
Reglamento Interno del Comité Técnico del FIPASAHEM, artículos 31 a 34. No se
declara para los otros programas porque no está acreditada.
"""

from app.general.comision import Politica
from app.programas.psa.comision import COMISION as PSA


def comision_de(programa: str) -> Politica:
    clave = (programa or "").strip().upper()
    if clave != "PSA":
        raise ValueError("La Comisión de Verificación Técnica corresponde a PSAHEM")
    return PSA
