"""Credencial compartida de las cuentas sintéticas locales."""
import os
import subprocess

class CredencialesLocales:
    @staticmethod
    def password() -> str:
        valor = os.environ.get('CC_TEST_PASSWORD') or os.environ.get('FEPI_SOLICITANTE_PASSWORD')
        if valor:
            return valor
        try:
            r = subprocess.run(['security', 'find-generic-password', '-s', 'Probosque-FEPI.local.solicitantes', '-a', '__compartida__', '-w'], capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and r.stdout:
                return r.stdout.rstrip('\r\n')
        except (OSError, subprocess.SubprocessError):
            pass
        raise RuntimeError('No hay contraseña de prueba en el Llavero; define CC_TEST_PASSWORD en el entorno.')
