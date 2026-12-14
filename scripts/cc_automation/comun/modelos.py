"""Configuración y escenarios de la prueba local."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = 'http://localhost:8080'
PASOS = ('Refrendos', 'Solicitante', 'Predio', 'Datos técnicos', 'FO-PB-502', 'Documentos', 'Declaraciones', 'Revisión')

@dataclass(frozen=True)
class Escenario:
    codigo: str
    descripcion: str
    tipo: str | None = None

ESCENARIOS = tuple(Escenario(f'CC-TEST-{i:02d}', nombre, tipo) for i, (nombre, tipo) in enumerate((
    ('Propietario completo','propietario'), ('Poseedor completo','poseedor'), ('Otro tipo','otro'),
    ('Sociedad','sociedad'), ('Núcleo agrario','nucleo_agrario'), ('Documentación incompleta',None),
    ('Superficie fuera de límites',None), ('Datos técnicos incompatibles',None)), 1))

@dataclass
class Configuracion:
    correo: str
    password: str = field(repr=False)
    tipo: str = ''
    grupos: list[str] = field(default_factory=list)
    municipio: str = ''
    escenario: str = ''
    folio: str = ''
    convocatoria_id: int | None = None
    accion: str = 'revisar'
    programa: str = 'CC'

@dataclass
class Evidencia:
    escenario: str
    tipo: str
    municipio: str
    resultados: list[dict[str, Any]] = field(default_factory=list)
    capturas: list[str] = field(default_factory=list)
    http_errores: list[dict[str, Any]] = field(default_factory=list)
    errores_playwright: list[str] = field(default_factory=list)
    estado_final: str = 'NOT_VERIFIED'
    programa: str = 'CC'
