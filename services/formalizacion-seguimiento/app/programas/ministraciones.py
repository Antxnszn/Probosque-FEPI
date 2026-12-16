"""Tarifas y cortes históricos por programa. La marca publicada tiene precedencia."""

from app.general.ministraciones import PoliticaPago
from app.programas import seleccionar
from app.programas.cc.ministraciones import PAGO as CC
from app.programas.mfs.ministraciones import PAGO as MFS
from app.programas.ps.ministraciones import PAGO as PS
from app.programas.psa.ministraciones import PAGO as PSA
from app.programas.rhf.ministraciones import PAGO as RHF

PAGO = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def pago_de(programa: str) -> PoliticaPago:
    return seleccionar(PAGO, programa)
