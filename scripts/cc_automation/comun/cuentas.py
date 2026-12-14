"""Selector de cuentas sintéticas para PROBOSQUE local (macOS)."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path


@dataclass(frozen=True)
class Cuenta:
    id: int
    nombre: str
    correo: str


class SelectorSolicitantes:
    SERVICE = 'Probosque-FEPI.local.solicitantes'
    COMUN = '__compartida__'
    SQL = """SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.correo), '[]'::json)
FROM (SELECT id, nombre, correo FROM cuenta
WHERE clase = 'solicitante' AND activo IS TRUE
AND lower(correo) LIKE '%@example.test') AS t;"""

    def __init__(self, scripts: Path | None = None) -> None:
        self.scripts = scripts or Path(__file__).resolve().parents[2]
        self.compose = self.scripts.parent / 'infra' / 'docker-compose.yml'

    def listar(self, programa: str | None = None) -> list[Cuenta]:
        if not self.compose.is_file():
            raise RuntimeError(f'No existe {self.compose}')

        permitidos = None

        if programa:
            from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA

            programa = programa.strip().upper()

            if programa not in CUENTAS_POR_PROGRAMA:
                raise ValueError(f'Programa no soportado: {programa}')

            permitidos = {
                cuenta.correo.lower()
                for cuenta in CUENTAS_POR_PROGRAMA[programa]
            }

        cmd = [
            'docker', 'compose', '-f', str(self.compose),
            'exec', '-T', 'db', 'sh', '-c',
            'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" '
            '-d fepi_orquestador -At -c "$1"',
            'sh', self.SQL
        ]

        try:
            result = subprocess.run(
                cmd,
                cwd=self.scripts.parent,
                capture_output=True,
                text=True,
                check=True,
                timeout=20
            )

            rows = json.loads(result.stdout)

            cuentas = [
                Cuenta(int(r['id']), str(r['nombre']), str(r['correo']))
                for r in rows
                if str(r['correo']).lower().endswith('@example.test')
            ]

            if permitidos is not None:
                cuentas = [
                    cuenta for cuenta in cuentas
                    if cuenta.correo.lower() in permitidos
                ]

            return cuentas

        except (subprocess.SubprocessError, OSError, ValueError, KeyError) as exc:
            raise RuntimeError(
                'No se pudieron consultar los solicitantes locales. '
                'Comprueba Docker Compose y la base fepi_orquestador.'
            ) from exc

    def elegir(self, programa: str | None = None) -> Cuenta | None:
        cuentas = self.listar(programa)

        if not cuentas:
            raise RuntimeError(
                f'No hay solicitantes de prueba activos para {programa or "los programas disponibles"}.'
            )

        print(f'\n--- SOLICITANTES DE PRUEBA: {programa or "TODOS"} ---')

        for i, cuenta in enumerate(cuentas, 1):
            print(f'{i}. {cuenta.nombre} — {cuenta.correo}')

        print('0. Cancelar')

        while True:
            try:
                numero = int(input('Selecciona el solicitante: ').strip())

            except ValueError:
                print('Introduce un número del menú.')
                continue

            except (EOFError, KeyboardInterrupt):
                return None

            if numero == 0:
                return None

            if 1 <= numero <= len(cuentas):
                return cuentas[numero - 1]

            print('Opción fuera de rango.')

    @classmethod
    def _leer_llavero(cls, cuenta: str) -> str | None:
        if not shutil.which('security'):
            return None
        r = subprocess.run(['security', 'find-generic-password', '-s', cls.SERVICE,
                            '-a', cuenta, '-w'], capture_output=True, text=True, timeout=30)
        return r.stdout.rstrip('\r\n') if r.returncode == 0 and r.stdout else None

    @classmethod
    def registrar(cls, correo: str, password: str) -> None:
        if correo != cls.COMUN and not correo.lower().endswith('@example.test'):
            raise ValueError('Solo se permiten cuentas sintéticas @example.test.')
        if not password or '\n' in password or '\r' in password:
            raise ValueError('Contraseña vacía o inválida.')
        if not shutil.which('security'):
            raise RuntimeError('El registro requiere el Llavero de macOS.')
        # No imprimir el secreto ni los argumentos del proceso. security recibe
        # la contraseña como argumento local; es una operación puntual de registro.
        r = subprocess.run(['security', 'add-generic-password', '-U', '-s', cls.SERVICE,
                            '-a', correo, '-w', password], capture_output=True, timeout=30)
        if r.returncode:
            raise RuntimeError('No se pudo registrar la credencial en el Llavero.')

    def password(self, cuenta: Cuenta) -> str:
        if not cuenta.correo.lower().endswith('@example.test'):
            raise ValueError('Cuenta fuera del entorno sintético.')
        password = (self._leer_llavero(cuenta.correo) or os.getenv('CC_TEST_PASSWORD')
                    or self._leer_llavero(self.COMUN))
        if not password:
            from cc_automation.comun.credenciales import CredencialesLocales
            password = CredencialesLocales.password()
        if not password:
            raise RuntimeError(f'No hay credencial de prueba configurada para {cuenta.correo}. '
                               'Ejecuta uv run cc_automation/cuentas.py --registrar '
                               'o --registrar-comun una sola vez.')
        return password

    def seleccionar(self, programa: str | None = None) -> tuple[str, str] | None:
        cuenta = self.elegir(programa)

        if cuenta is None:
            return None

        return cuenta.correo, self.password(cuenta)


def main() -> None:
    from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA

    parser = argparse.ArgumentParser(description=__doc__)

    group = parser.add_mutually_exclusive_group(required=True)

    group.add_argument(
        '--registrar',
        action='store_true',
        help='Registrar credencial de una cuenta'
    )

    group.add_argument(
        '--registrar-comun',
        action='store_true',
        help='Registrar contraseña compartida de cuentas de prueba'
    )

    group.add_argument(
        '--listar',
        action='store_true',
        help='Listar cuentas sin leer credenciales'
    )

    parser.add_argument(
        '--programa',
        type=str.upper,
        choices=sorted(CUENTAS_POR_PROGRAMA),
        help='Filtrar solicitantes por programa'
    )

    args = parser.parse_args()
    selector = SelectorSolicitantes()

    if args.listar:
        cuentas = selector.listar(args.programa)

        for cuenta in cuentas:
            print(f'{cuenta.id} | {cuenta.nombre} | {cuenta.correo}')

        print(f'\nTotal de solicitantes: {len(cuentas)}')
        return

    if args.registrar_comun:
        correo = selector.COMUN

    else:
        cuenta = selector.elegir(args.programa)

        if cuenta is None:
            return

        correo = cuenta.correo

    from cc_automation.comun.credenciales import CredencialesLocales

    password = CredencialesLocales.password()
    selector.registrar(correo, password)

    print('[OK] Credencial registrada en el Llavero de macOS.')

if __name__ == '__main__':
    main()
