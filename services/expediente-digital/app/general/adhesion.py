"""Reglas del contrato de adhesión y de las piezas que lo acompañan."""

from app.general.periodo import CLASE_CONTRATO
from app.general.superficie import numero_superficie, superficie_asignada
from app.programas.periodo import pide_clabe, periodo_de


def documento(fila, clase: str):
    return next((item for item in fila.documentos if item.clase == clase), None)


def documento_contrato(fila):
    """Documento del contrato de adhesión, ya sea el archivo directo o el formalizado."""
    adhesion = documento(fila, CLASE_CONTRATO)
    if adhesion is not None:
        return adhesion
    if fila.contrato is None:
        return None
    return next((item for item in fila.documentos if item.id == fila.contrato.documento_id), None)


def falta_proyecto(fila) -> bool:
    if not periodo_de(fila.programa).ajuste_proyecto:
        return False
    asignada = superficie_asignada(fila)
    pedida = numero_superficie(fila.superficie_ha)
    if asignada is None or pedida is None or asignada >= pedida:
        return False
    return not any(item.clase == "proyecto_tecnico_ajustado" for item in fila.documentos)


def pendiente(fila) -> bool:
    if fila.estado != "resuelta" or fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        return False
    if fila.contrato is not None and fila.contrato.formalizado:
        return False
    return not any(item.clase == CLASE_CONTRATO for item in fila.documentos)


def piezas(fila) -> list[tuple[str, str, str]]:
    lista = [("archivo", CLASE_CONTRATO, "Contrato de adhesión")]
    extra = periodo_de(fila.programa).adhesion
    if extra:
        lista.append(extra)
    if falta_proyecto(fila):
        lista.append(("proyecto", "proyecto_tecnico_ajustado", "PTRFI ajustado"))
    if pide_clabe(fila):
        lista.append(("documento_bancario", "documento_bancario", "Documento bancario"))
    return lista


def estado(fila) -> str:
    if falta_proyecto(fila):
        return "falta_proyecto"
    if documento(fila, CLASE_CONTRATO) is not None:
        return "en_expediente"
    return "pendiente"


def instrumento(fila) -> str:
    contrato = documento(fila, CLASE_CONTRATO)
    if contrato is not None and "convenio" in (contrato.titulo or "").lower():
        return "convenio"
    return "adhesion"
