"""Consultas sin efectos de escritura sobre los datos enviados por Expediente."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencias import expediente
from app.api.contratos import Pase, Tablero
from app.general.cierre import Caso, resultado
from app.general.indicadores import Registro
from app.programas.indicadores import INDICADORES, resumen

router = APIRouter(prefix="/interno/v1", tags=["evaluacion"], dependencies=[Depends(expediente)])


def validar_lote(filas: list[Registro] | list[Caso]) -> None:
    if any(f.programa not in INDICADORES for f in filas):
        raise HTTPException(422, "El programa no es uno de los cinco")
    if len({f.referencia for f in filas}) != len(filas):
        raise HTTPException(422, "La referencia de expediente está repetida")


@router.post("/indicadores", response_model=list[Tablero])
def indicadores(filas: list[Registro]):
    validar_lote(filas)
    return resumen(filas)


@router.post("/cierres", response_model=list[Pase])
def cierres(filas: list[Caso]):
    validar_lote(filas)
    return [Pase(referencia=f.referencia, resultado=resultado(f)) for f in filas]
