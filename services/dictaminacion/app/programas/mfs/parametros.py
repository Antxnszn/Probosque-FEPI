"""Revisión de gabinete para Manejo Forestal Sustentable."""

from app.general.numeros import numero
from app.general.parametros import (
    Contexto,
    Parametro,
    estado,
    fila,
    marca,
    medida,
    pendiente,
)


def _anp(anp: str, permitido: str) -> Parametro:
    umbral = "Si el predio está en un ANP federal, el aprovechamiento debe estar permitido"
    if anp not in ("si", "no") or anp == "si" and permitido not in ("si", "no"):
        return pendiente("ANP federal", umbral)
    texto = "No"
    if anp == "si":
        condicion = "está permitido" if permitido == "si" else "no está permitido"
        texto = f"Sí, y el aprovechamiento {condicion}"
    return fila("ANP federal", texto, umbral, estado(anp == "no" or permitido == "si"))


def evaluar(ctx: Contexto) -> list[Parametro]:
    datos = ctx.medicion
    return [
        medida(
            "Superficie arbolada factible",
            numero(datos.get("superficie_arbolada")),
            "ha",
            "Debe existir superficie arbolada factible para el aprovechamiento",
            lambda n: n > 0,
        ),
        _anp(datos.get("anp_federal", ""), datos.get("aprovechamiento_permitido", "")),
        marca(
            "Sobreposición",
            datos.get("sobreposicion"),
            "El polígono no debe encimarse con otro predio o con otro programa",
            excluir=True,
        ),
        fila(
            "Certificación FSC",
            "Solicitada" if ctx.certificado else "No solicitada",
            "Si se solicita, el certificado se revisa como documento",
            "registra" if ctx.certificado else "no_aplica",
            "Se revisa el documento" if ctx.certificado else "No aplica",
        ),
    ]
