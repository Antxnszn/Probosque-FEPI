"""Decisiones de formalización, ministraciones y seguimiento sin acceso a bases externas."""

from fastapi import APIRouter, Depends, HTTPException

from app.actor import expediente
from app.contratos import Condiciones, PlanPago, Resultado
from app.general.adhesion import ConsultaAdhesion, renglones
from app.general.ministraciones import SolicitudPago, plan
from app.general.seguimiento import ResultadoRegistrado, Verificacion, resolver
from app.programas.adhesion import adhesion_de
from app.programas.ministraciones import pago_de

router = APIRouter(prefix="/interno/v1", tags=["evaluacion"], dependencies=[Depends(expediente)])


def verificar_referencias(filas: list[SolicitudPago] | list[ConsultaAdhesion]) -> None:
    if len({fila.referencia for fila in filas}) != len(filas):
        raise HTTPException(422, "La referencia de expediente está repetida")


@router.post("/ministraciones", response_model=list[PlanPago])
def ministraciones(filas: list[SolicitudPago]):
    verificar_referencias(filas)
    try:
        return [plan(f, pago_de(f.programa)) for f in filas]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/adhesiones", response_model=list[Condiciones])
def adhesiones(filas: list[ConsultaAdhesion]):
    verificar_referencias(filas)
    try:
        return [adhesion_de(f.programa).evaluar(f) for f in filas]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/compromisos", response_model=list[str])
def compromisos(textos: list[str]):
    try:
        return renglones(textos)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/seguimiento", response_model=Resultado)
def seguimiento(visita: Verificacion):
    try:
        return resolver(visita, adhesion_de(visita.programa))
    except ResultadoRegistrado as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
