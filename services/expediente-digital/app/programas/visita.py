"""Reglas del informe de campo o de gabinete según el expediente."""

from app.general.visita import Visita
from app.programas import seleccionar
from app.programas.cc.visita import VISITA as CC
from app.programas.mfs.visita import VISITA as MFS
from app.programas.ps.visita import VISITA as PS
from app.programas.psa.visita import VISITA as PSA
from app.programas.rhf.visita import VISITA as RHF

VISITA = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def visita_de(programa: str) -> Visita:
    return seleccionar(VISITA, programa)
