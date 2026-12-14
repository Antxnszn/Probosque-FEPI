"""Generación de datos sintéticos y credenciales de la cuenta local de prueba."""
import ast
import os
import secrets
import string
from pathlib import Path
from cc_automation.modelos import ROOT
from cc_automation.registro_solicitante import CASOS

class DatosFicticios:
    """Construye nombres identificables como ficción, sin datos personales."""
    def crear(self, tipo: str) -> dict:
        base = dict(CASOS[tipo])
        for papel in ('titular', 'segunda', 'secretaria', 'tesoreria'):
            if papel in base:
                parte = ''.join(secrets.choice(string.ascii_uppercase) for _ in range(6))
                base[papel] = ('Ficticio' + parte, 'Prueba', 'Sinvalidez')
        if tipo == 'nucleo_agrario':
            base['segunda'] = base['secretaria']
        if base['denominacion']:
            base['denominacion'] += ' ' + secrets.token_hex(4).upper()
        return base

    def curp_prueba(self) -> str:
        # Identificador sintético de formato aceptado; no pretende ser una CURP real.
        return 'TEST900101XXX' + secrets.token_hex(3).upper()[:5]

class CredencialesPrueba:
    """Reutiliza la cuenta demo existente o variables de entorno, sin escribir secretos."""
    def obtener(self) -> tuple[str, str]:
        correo = os.environ.get('FEPI_SOLICITANTE_CORREO', 'solicitante01@example.test')
        password = os.environ.get('FEPI_SOLICITANTE_PASSWORD')
        if not correo.lower().endswith(('@example.test', '@example.invalid')):
            raise ValueError('La cuenta debe ser ficticia y terminar en @example.test o @example.invalid.')
        if not password:
            from cc_automation.credenciales import CredencialesLocales
            password = CredencialesLocales.password()
        return correo, password
