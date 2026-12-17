"""Estado, datos del comprobante y clasificación contable del reintegro."""

from decimal import Decimal

from app.general.superficie import hectareas
from app.programas.periodo import periodo_de

CAUSAS = {
    "reglas": "Incumplimiento de la convocatoria, las reglas o el contrato de adhesión",
    "falsa": "Información falsa, o conflicto de propiedad, posesión o litigio",
    "desistimiento": "Desistimiento del apoyo",
    "superficie": "Actividades menores al 70 % de la superficie asignada",
}


def _estado(caso) -> str:
    if caso.deposito_en:
        return "depositado"
    if caso.aviso_en:
        return "avisado"
    if caso.fecha_acuerdo:
        return "acordado"
    return "hallazgo"


def _porcentaje(caso, fila) -> str:
    asignada = hectareas(fila)
    if caso.superficie_acreditada is None or asignada is None or asignada <= 0:
        return ""
    return f"{(Decimal(str(caso.superficie_acreditada)) / Decimal(str(asignada)) * 100).quantize(Decimal('1'))} %"


def entra_a_bolsa(programa: str, monto: str) -> bool:
    periodo_de(programa)
    return Decimal(str(monto or "0")) > 0


def _medio(fila, monto: str) -> str:
    if periodo_de(fila.programa).fiduciaria:
        return "fideicomiso"
    if not entra_a_bolsa(fila.programa, monto):
        return "especie"
    return "economico"


def pieza(caso, fila) -> dict:
    asignada = hectareas(fila)
    return {
        "id": caso.id,
        "solicitud_id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "causa": caso.causa,
        "titulo": CAUSAS.get(caso.causa, caso.causa),
        "superficie_acreditada": caso.superficie_acreditada,
        "superficie_asignada": float(asignada) if asignada is not None else None,
        "porcentaje": _porcentaje(caso, fila),
        "monto": caso.monto,
        "medio": _medio(fila, caso.monto),
        "planta": "El costo oficial de la planta no establecida no entra a esta bolsa." if periodo_de(fila.programa).planta else "",
        "acuerdo": caso.acuerdo or "",
        "fecha_acuerdo": caso.fecha_acuerdo.isoformat() if caso.fecha_acuerdo else "",
        "banco": caso.banco or "",
        "clabe": caso.clabe or "",
        "aviso": caso.aviso_en.isoformat() if caso.aviso_en else "",
        "deposito": caso.deposito_en.isoformat() if caso.deposito_en else "",
        "estado": _estado(caso),
    }
