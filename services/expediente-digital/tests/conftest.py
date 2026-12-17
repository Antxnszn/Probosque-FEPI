"""Pruebas de contrato por REST con cada aplicación ASGI en su proceso y directorio.

Solo se sustituye el transporte de red y, en el proceso proveedor, la base de datos
por una SQLite aislada. Se conservan cabeceras, JSON, dependencias, validación de
FastAPI, persistencia y respuesta del proveedor real. No se comparten sesiones ni
modelos entre servicios.
"""

import json
import os
from pathlib import Path
from subprocess import PIPE, Popen
import sys

import pytest

from app.infraestructura.configuracion import settings
from app.infraestructura.clientes import http

RAIZ = Path(__file__).resolve().parents[3]


class Proveedores:
    def __init__(self, directorio: Path):
        self.directorio = directorio
        self.procesos = {}
        self.bases = {}
        self.servicios = {
            settings.dictaminacion_url: "dictaminacion",
            settings.formalizacion_seguimiento_url: "formalizacion-seguimiento",
            settings.metricas_cierre_url: "metricas-cierre",
        }

    def _base(self, servicio: str) -> Path:
        if servicio not in self.bases:
            self.bases[servicio] = self.directorio / f"{servicio}.sqlite"
        return self.bases[servicio]

    def enviar(self, origen, ruta, cuerpo, cabeceras):
        servicio = self.servicios[origen]
        if servicio not in self.procesos:
            directorio = RAIZ / "services" / servicio
            self.procesos[servicio] = Popen(
                ["uv", "run", "--directory", str(directorio), "--no-sync", "python",
                 str(RAIZ / "infra" / "pruebas" / "proveedor.py")],
                stdin=PIPE, stdout=PIPE, text=True, encoding="utf-8",
                env={**os.environ, "PYTHONPATH": str(directorio), "UV_PROJECT_ENVIRONMENT": sys.prefix,
                     "INTERNO_TOKEN": settings.interno_token, "PYTHONDONTWRITEBYTECODE": "1",
                     "SYNC_DATABASE_URL": f"sqlite:///{self._base(servicio)}"},
            )
        proceso = self.procesos[servicio]
        proceso.stdin.write(json.dumps([ruta, cuerpo.decode(), cabeceras]) + "\n")
        proceso.stdin.flush()
        respuesta = proceso.stdout.readline()
        assert respuesta, f"Se detuvo el proveedor {servicio}"
        estado, texto = json.loads(respuesta)
        return estado, texto.encode()

    def limpiar(self) -> None:
        """Vacía las bases aisladas entre pruebas sin reiniciar los procesos."""
        import sqlite3

        for servicio in list(self.procesos):
            base = self._base(servicio)
            if not base.exists():
                continue
            with sqlite3.connect(base, timeout=15) as conexion:
                tablas = [
                    fila[0]
                    for fila in conexion.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    )
                ]
                conexion.execute("PRAGMA foreign_keys=OFF")
                for tabla in tablas:
                    conexion.execute(f'DELETE FROM "{tabla}"')
                conexion.commit()

    def cerrar(self):
        for proceso in self.procesos.values():
            proceso.stdin.close()
            proceso.stdout.close()
            assert proceso.wait(timeout=15) == 0


@pytest.fixture(scope="session")
def proveedores(tmp_path_factory):
    servidores = Proveedores(tmp_path_factory.mktemp("proveedores"))
    yield servidores
    servidores.cerrar()


@pytest.fixture(autouse=True)
def transporte_aislado(monkeypatch, proveedores):
    monkeypatch.setattr(http, "enviar", proveedores.enviar)
    yield
    proveedores.limpiar()
