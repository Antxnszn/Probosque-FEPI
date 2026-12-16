"""Registro de políticas de postulación y formatos por clave de convocatoria."""

from app.general.requisitos import Postulacion
from app.programas import seleccionar
from app.programas.cc.postulacion import POSTULACION as CC
from app.programas.mfs.postulacion import POSTULACION as MFS
from app.programas.ps.postulacion import POSTULACION as PS
from app.programas.psa.postulacion import POSTULACION as PSA
from app.programas.rhf.postulacion import POSTULACION as RHF

POSTULACION = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}
PROGRAMAS = {clave: politica.nombre for clave, politica in POSTULACION.items()}
TECNICOS = {clave: politica.tecnicos for clave, politica in POSTULACION.items()}

MARCAS_TECNICAS = {campo for politica in POSTULACION.values() for campo in politica.marcas}
DEPENDE_DE = {campo: marca for politica in POSTULACION.values() for campo, marca in politica.dependencias}


def postulacion_de(programa: str) -> Postulacion:
    return seleccionar(POSTULACION, programa)
