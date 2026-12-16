"""Evaluación previa de dictámenes y actos. Sin escritura de resoluciones ni movimientos."""

from fastapi import APIRouter, Depends, HTTPException

from app.actor import expediente
from app.contratos import Asignada, Asistencia, DecisionLista, Juridico, Resuelta, Situacion, Tecnico
from app.general.comite import Sesion, asistencia
from app.general.dictamen import Ausente, Conflicto, Revision, Tecnica, juridico, tecnico
from app.general.listas import Asignacion, Par, Publicacion, Resolucion, asignar, publicar, resolver, situacion
from app.programas.comite import COMITE, comite_de
from app.programas.dictamen import dictamen_de

router = APIRouter(prefix="/interno/v1", tags=["evaluacion"], dependencies=[Depends(expediente)])


def decidir(operacion, *args):
    try:
        return operacion(*args)
    except Ausente as exc:
        raise HTTPException(404, str(exc)) from exc
    except Conflicto as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/juridico", response_model=Juridico)
def revisar(fila: Revision):
    return decidir(juridico, fila, decidir(dictamen_de, fila.programa))


@router.post("/tecnico", response_model=Tecnico, response_model_exclude_unset=True)
def evaluar(fila: Tecnica):
    return decidir(tecnico, fila, decidir(dictamen_de, fila.programa))


@router.post("/situaciones", response_model=list[Situacion])
def consultar(pares: list[Par]):
    if len({p.referencia for p in pares}) != len(pares):
        raise HTTPException(422, "La referencia de expediente está repetida")
    return [situacion(p) for p in pares]


@router.post("/asignacion", response_model=Asignada)
def asignacion(fila: Asignacion):
    return decidir(asignar, fila)


@router.post("/resolucion", response_model=Resuelta)
def resolucion(fila: Resolucion):
    return decidir(resolver, fila)


@router.post("/publicacion", response_model=list[DecisionLista])
def publicacion(cuerpo: Publicacion):
    return decidir(publicar, cuerpo, decidir(comite_de, cuerpo.programa))


@router.post("/sesion", response_model=Asistencia)
def sesion(cuerpo: Sesion):
    if cuerpo.programa not in COMITE:
        raise HTTPException(422, "El programa no tiene sesión de comité")
    return decidir(asistencia, cuerpo, comite_de(cuerpo.programa))
