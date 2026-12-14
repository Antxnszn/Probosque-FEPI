"""Generación de datos sintéticos y credenciales locales de prueba."""

import os
import secrets
import string

from cc_automation.comun.modelos import ROOT
from cc_automation.comun.registro_solicitante import CASOS
from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA


class DatosFicticios:
    """Construye datos ficticios sin información personal real."""

    def crear(self, tipo: str, programa: str = 'CC') -> dict:
        programa = programa.strip().upper()

        if programa not in CUENTAS_POR_PROGRAMA:
            raise ValueError(f'Programa no soportado: {programa}')

        if tipo not in CASOS:
            raise ValueError(f'Tipo de solicitante no soportado: {tipo}')

        base = dict(CASOS[tipo])

        for papel in ('titular', 'segunda', 'secretaria', 'tesoreria'):
            if papel in base:
                parte = ''.join(
                    secrets.choice(string.ascii_uppercase)
                    for _ in range(6)
                )

                base[papel] = (
                    f'Ficticio{parte}',
                    'Prueba',
                    'Sinvalidez'
                )

        if tipo == 'nucleo_agrario':
            base['segunda'] = base['secretaria']

        if base['denominacion']:
            base['denominacion'] = base['denominacion'].replace(
                'CC TEST',
                f'{programa} TEST'
            )

            base['denominacion'] += ' ' + secrets.token_hex(4).upper()

        return base

    def curp_prueba(self) -> str:
        return 'TEST900101XXX' + secrets.token_hex(3).upper()[:5]


class CredencialesPrueba:
    """Obtiene credenciales locales sin almacenar secretos en el código."""

    def obtener(self) -> tuple[str, str]:
        correo = os.environ.get(
            'FEPI_SOLICITANTE_CORREO',
            'solicitante01@example.test'
        )

        password = os.environ.get('FEPI_SOLICITANTE_PASSWORD')

        if not correo.lower().endswith(
            ('@example.test', '@example.invalid')
        ):
            raise ValueError('La cuenta debe ser ficticia.')

        if not password:
            from cc_automation.comun.credenciales import CredencialesLocales

            password = CredencialesLocales.password()

        return correo, password