"""Registro explícito de indicadores y orden de presentación de UIPPE."""

from collections.abc import Callable

from app.general.indicadores import Registro, fila_padron
from app.programas import seleccionar
from app.programas.cc.indicadores import indicadores as CC
from app.programas.mfs.indicadores import indicadores as MFS
from app.programas.ps.indicadores import indicadores as PS
from app.programas.psa.indicadores import indicadores as PSA
from app.programas.rhf.indicadores import indicadores as RHF

INDICADORES: dict[str, Callable[[list[Registro]], list[dict]]] = {
    "CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS,
}


def resumen(filas: list[Registro]) -> list[dict]:
    grupos = {programa: [] for programa in INDICADORES}
    for fila in filas:
        seleccionar(grupos, fila.programa).append(fila)
    resultados = []
    for programa, grupo in grupos.items():
        beneficiarios = [r for r in grupo if r.resultado == "aprobada"]
        resultados.append({
            "programa": programa,
            "beneficiario": len(beneficiarios),
            "lista_espera": sum(r.resultado == "lista_espera" for r in grupo),
            "fuera": sum(r.resultado == "no_aprobada" for r in grupo),
            "disponibles": INDICADORES[programa](beneficiarios),
            "padron": [fila_padron(r) for r in beneficiarios],
        })
    return resultados
