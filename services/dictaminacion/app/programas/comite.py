"""Políticas de integración de Comité por programa."""

from app.general.comite import Comite
from app.programas import seleccionar
from app.programas.cc.comite import COMITE as CC
from app.programas.mfs.comite import COMITE as MFS
from app.programas.ps.comite import COMITE as PS
from app.programas.psa.comite import COMITE as PSA
from app.programas.rhf.comite import COMITE as RHF

COMITE = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def comite_de(programa: str) -> Comite:
    return seleccionar(COMITE, programa)


def sesion_de(programa: str) -> Comite:
    """Comité que sesiona para el programa. La clave desconocida se rechaza como dato."""
    if programa not in COMITE:
        raise ValueError("El programa no tiene sesión de comité")
    return COMITE[programa]
