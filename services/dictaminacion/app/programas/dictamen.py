"""Criterios de elegibilidad y revisión de gabinete por programa."""

from app.general.dictamen import PoliticaDictamen
from app.programas import seleccionar
from app.programas.cc.dictamen import DICTAMEN as CC
from app.programas.mfs.dictamen import DICTAMEN as MFS
from app.programas.ps.dictamen import DICTAMEN as PS
from app.programas.psa.dictamen import DICTAMEN as PSA
from app.programas.rhf.dictamen import DICTAMEN as RHF

DICTAMEN = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def dictamen_de(programa: str) -> PoliticaDictamen:
    return seleccionar(DICTAMEN, programa)
