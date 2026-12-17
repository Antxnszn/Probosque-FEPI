"""Reglas de la cuenta bancaria del beneficiario."""

import re

from app.general.errores import DatoInvalido
from app.general.periodo import BANCOS
from app.programas.periodo import pide_clabe

PATRON_CLABE = re.compile(r"\d{18}")


def clabe_de(fila, texto: str, formalizado: str) -> str:
    """Devuelve la CLABE aplicable o vacío si el programa paga en especie o con cheque."""
    if not pide_clabe(fila):
        return ""
    digitos = "".join(caracter for caracter in texto if caracter.isdigit())
    if not digitos and fila.contrato is not None:
        digitos = fila.contrato.clabe or ""
    if digitos and not PATRON_CLABE.fullmatch(digitos):
        raise DatoInvalido("La CLABE tiene 18 dígitos")
    if formalizado == "si" and not PATRON_CLABE.fullmatch(digitos):
        raise DatoInvalido("La CLABE tiene 18 dígitos")
    return digitos


def datos_bancarios(fila, banco: str, cuenta: str, clabe: str) -> dict | None:
    """Valida y normaliza banco, cuenta y CLABE cuando el programa los pide."""
    if not pide_clabe(fila):
        return None
    nombre = " ".join(banco.split())
    numero = "".join(caracter for caracter in cuenta if caracter.isdigit())
    digitos = "".join(caracter for caracter in clabe if caracter.isdigit())
    if nombre not in BANCOS:
        raise DatoInvalido("Elige el banco")
    if not numero or len(numero) > 20:
        raise DatoInvalido("El número de cuenta es el de ese banco")
    if not PATRON_CLABE.fullmatch(digitos):
        raise DatoInvalido("La CLABE tiene 18 dígitos")
    return {"banco": nombre, "cuenta": numero, "clabe": digitos}
