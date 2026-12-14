"""Fictional account catalog by program and applicant profile."""
from dataclasses import dataclass
import re

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
NOMBRES_PROGRAMAS = {
    'CC': 'Capturando Carbono',
    'PSA': 'Pago por Servicios Ambientales Hidrológicos',
    'RHF': 'Restauración Hidrológico-Forestal',
    'PS': 'Plantaciones Sustentables',
    'MFS': 'Manejo Forestal Sustentable',
}
TIPOS = ('propietario', 'poseedor', 'otro', 'sociedad', 'nucleo_agrario')
PERFILES = {
    'propietario': ('Propietario', 'propietario'),
    'poseedor': ('Poseedor', 'poseedor'),
    'otro': ('Otro', 'otro'),
    'sociedad': ('Sociedad', 'sociedad'),
    'nucleo_agrario': ('Núcleo Agrario', 'nucleoagrario'),
}


@dataclass(frozen=True)
class CuentaPrograma:
    programa: str
    tipo: str
    nombre: str
    correo: str


def cuenta_programa(programa: str, tipo: str, consecutivo: int | None = None) -> CuentaPrograma:
    programa = programa.strip().upper()
    if programa not in PROGRAMAS or tipo not in PERFILES:
        raise ValueError('Programa o perfil no soportado.')
    if consecutivo is not None and (not isinstance(consecutivo, int) or isinstance(consecutivo, bool) or consecutivo < 1):
        raise ValueError('El consecutivo debe ser un entero positivo.')
    etiqueta, usuario = PERFILES[tipo]
    sufijo = f'.{consecutivo:03d}' if consecutivo is not None else ''
    nombre = f'{programa} Solicitante {etiqueta}'
    if consecutivo is not None:
        nombre += f' Prueba {consecutivo:03d}'
    return CuentaPrograma(programa, tipo, nombre, f'{programa.lower()}.{usuario}{sufijo}@example.test')


CUENTAS_POR_PROGRAMA = {
    programa: tuple(cuenta_programa(programa, tipo) for tipo in TIPOS)
    for programa in PROGRAMAS
}
CUENTAS_CC = CUENTAS_POR_PROGRAMA['CC']
CUENTAS_PSA = CUENTAS_POR_PROGRAMA['PSA']
CUENTAS_RHF = CUENTAS_POR_PROGRAMA['RHF']
CUENTAS_PS = CUENTAS_POR_PROGRAMA['PS']
CUENTAS_MFS = CUENTAS_POR_PROGRAMA['MFS']


def identificar_cuenta(correo: str) -> CuentaPrograma | None:
    """Identify base and additional accounts without checking existence or activity."""
    correo = correo.strip().lower()
    for programa in PROGRAMAS:
        for tipo in TIPOS:
            base = cuenta_programa(programa, tipo)
            if correo == base.correo:
                return base
            prefijo = base.correo.split('@', 1)[0]
            m = re.fullmatch(re.escape(prefijo) + r'\.(\d{3,})@example\.test', correo)
            if m and int(m[1]) > 0:
                adicional = cuenta_programa(programa, tipo, int(m[1]))
                if adicional.correo == correo:
                    return adicional
    return None


def siguiente_cuenta(programa: str, tipo: str, correos: set[str]) -> CuentaPrograma:
    """Use the next visible sequence number, including inactive account emails."""
    programa = programa.upper()
    base = cuenta_programa(programa, tipo)
    patron = re.compile(re.escape(base.correo.split('@')[0]) + r'\.(\d+)@example\.test', re.I)
    existentes = [int(m[1]) for correo in correos if (m := patron.fullmatch(correo.strip()))]
    return cuenta_programa(programa, tipo, max(existentes, default=0) + 1)
