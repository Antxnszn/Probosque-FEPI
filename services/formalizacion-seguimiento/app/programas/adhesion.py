"""Condiciones de firma, nota de pago y tipo de apoyo."""

from app.general.adhesion import PoliticaAdhesion
from app.programas import seleccionar
from app.programas.cc.adhesion import ADHESION as CC
from app.programas.mfs.adhesion import ADHESION as MFS
from app.programas.ps.adhesion import ADHESION as PS
from app.programas.psa.adhesion import ADHESION as PSA
from app.programas.rhf.adhesion import ADHESION as RHF

ADHESION = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def adhesion_de(programa: str) -> PoliticaAdhesion:
    return seleccionar(ADHESION, programa)
