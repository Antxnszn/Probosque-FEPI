"""Evaluación de mediciones por programa."""

from app.general.parametros import Evaluador
from app.programas import seleccionar
from app.programas.cc.parametros import evaluar as CC
from app.programas.mfs.parametros import evaluar as MFS
from app.programas.ps.parametros import evaluar as PS
from app.programas.psa.parametros import evaluar as PSA
from app.programas.rhf.parametros import evaluar as RHF

PARAMETROS = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def parametros_de(programa: str) -> Evaluador:
    return seleccionar(PARAMETROS, programa)
