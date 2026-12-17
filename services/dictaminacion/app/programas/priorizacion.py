"""Orden y superficie mínima de cada programa en la propuesta de lista."""

from app.general.priorizacion import Preferencia
from app.programas import seleccionar
from app.programas.cc.priorizacion import PREFERENCIA as CC
from app.programas.mfs.priorizacion import PREFERENCIA as MFS
from app.programas.ps.priorizacion import PREFERENCIA as PS
from app.programas.psa.priorizacion import PREFERENCIA as PSA
from app.programas.rhf.priorizacion import PREFERENCIA as RHF

PREFERENCIA = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def preferencia_de(programa: str) -> Preferencia:
    return seleccionar(PREFERENCIA, programa)
