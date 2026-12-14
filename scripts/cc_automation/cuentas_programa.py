"""Cuentas sintéticas por programa y tipo de persona."""
from dataclasses import dataclass

@dataclass(frozen=True)
class CuentaPrograma:
    programa: str
    tipo: str
    nombre: str
    correo: str

CUENTAS_CC = (
    CuentaPrograma('CC', 'propietario', 'CC Solicitante Propietario', 'cc.propietario@example.test'),
    CuentaPrograma('CC', 'poseedor', 'CC Solicitante Poseedor', 'cc.poseedor@example.test'),
    CuentaPrograma('CC', 'otro', 'CC Solicitante Otro', 'cc.otro@example.test'),
    CuentaPrograma('CC', 'sociedad', 'CC Solicitante Sociedad', 'cc.sociedad@example.test'),
    CuentaPrograma('CC', 'nucleo_agrario', 'CC Solicitante Núcleo Agrario', 'cc.nucleoagrario@example.test'),
)

CUENTAS_POR_PROGRAMA = {'CC': CUENTAS_CC}
