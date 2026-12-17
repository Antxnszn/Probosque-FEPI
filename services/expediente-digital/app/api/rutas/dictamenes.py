"""Frontera del dictamen jurídico: contexto, proyección, reversión y exportación."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencias import actor, exige, servicio
from app.api.presentacion import serializar
from app.aplicacion import dictamen_juridico as casos
from app.aplicacion import dictamen_tecnico as casos_tecnicos
from app.contratos.dictaminacion import ProyeccionJuridica, ProyeccionTecnica, ReversionProyeccion
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["dictamenes"])


def _resolver(operacion, **kwargs):
    try:
        return operacion(**kwargs)
    except NoEncontrado as exc:
        raise HTTPException(404, str(exc)) from exc
    except Conflicto as exc:
        raise HTTPException(409, str(exc)) from exc
    except DatoInvalido as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/solicitudes/{solicitud_id}/dictamen-juridico/contexto")
def contexto(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    if quien["clase"] != "servicio":
        exige(quien, {"unidad_juridica"})
    return _resolver(casos.contexto, db=db, solicitud_id=solicitud_id, quien=quien)


@router.post("/solicitudes/{solicitud_id}/dictamen-juridico/proyeccion")
def proyectar(
    solicitud_id: int,
    cuerpo: ProyeccionJuridica,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien, {"orquestador"})
    fila, proyeccion = _resolver(casos.aplicar, db=db, solicitud_id=solicitud_id, cuerpo=cuerpo.model_dump(), quien=quien)
    return {"solicitud": serializar(fila, quien), "proyeccion": proyeccion}


@router.post("/solicitudes/{solicitud_id}/dictamen-juridico/reversion")
def revertir(
    solicitud_id: int,
    cuerpo: ReversionProyeccion,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    if quien["clase"] != "servicio":
        exige(quien, {"unidad_juridica"})
    fila, proyeccion = _resolver(casos.revertir, db=db, solicitud_id=solicitud_id, cuerpo=cuerpo.model_dump(), quien=quien)
    return {"solicitud": serializar(fila, quien), "proyeccion": proyeccion}


@router.get("/dictamenes-juridicos/exportar")
def exportar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    if quien["clase"] == "servicio":
        servicio(quien, {"orquestador", "dictaminacion"})
    else:
        exige(quien, {"unidad_juridica", "super_admin"})
    return casos.exportar(db)


@router.get("/solicitudes/{solicitud_id}/dictamen-tecnico/contexto")
def contexto_tecnico(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    if quien["clase"] != "servicio":
        exige(quien, {"area_tecnica"})
    return _resolver(casos_tecnicos.contexto, db=db, solicitud_id=solicitud_id, quien=quien)


@router.post("/solicitudes/{solicitud_id}/dictamen-tecnico/proyeccion")
def proyectar_tecnico(
    solicitud_id: int,
    cuerpo: ProyeccionTecnica,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    servicio(quien, {"orquestador"})
    fila, proyeccion = _resolver(casos_tecnicos.aplicar, db=db, solicitud_id=solicitud_id, cuerpo=cuerpo.model_dump(), quien=quien)
    return {"solicitud": serializar(fila, quien), "proyeccion": proyeccion}


@router.post("/solicitudes/{solicitud_id}/dictamen-tecnico/reversion")
def revertir_tecnico(
    solicitud_id: int,
    cuerpo: ReversionProyeccion,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    if quien["clase"] != "servicio":
        exige(quien, {"area_tecnica"})
    fila, proyeccion = _resolver(casos_tecnicos.revertir, db=db, solicitud_id=solicitud_id, cuerpo=cuerpo.model_dump(), quien=quien)
    return {"solicitud": serializar(fila, quien), "proyeccion": proyeccion}


@router.get("/dictamenes-tecnicos/exportar")
def exportar_tecnico(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    if quien["clase"] == "servicio":
        servicio(quien, {"orquestador", "dictaminacion"})
    else:
        exige(quien, {"area_tecnica", "super_admin"})
    return casos_tecnicos.exportar(db)
