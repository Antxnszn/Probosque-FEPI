"""Condiciones de pase a Gestión Documental. La decisión nunca persiste el acto."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Caso:
    referencia: int
    programa: str
    estado: str
    cerrado: bool
    en_periodo: bool
    depositado: bool
    informe_completo: bool
    paquete_listo: bool
    pedidos: int
    avisados: list[int]
    requiere_segunda: bool


def resultado(caso: Caso) -> str:
    if caso.cerrado or caso.estado in {"cerrada", "archivada"} or not caso.en_periodo:
        return ""
    if caso.depositado:
        return "reintegro"
    if not caso.informe_completo or not caso.paquete_listo:
        return ""
    if not caso.avisados or len(caso.avisados) != caso.pedidos:
        return ""
    if caso.requiere_segunda and 2 not in caso.avisados:
        return ""
    return "cierre"
