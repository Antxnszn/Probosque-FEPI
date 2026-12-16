"""Pruebas de contrato por REST con cada aplicación ASGI en su proceso y directorio.

Solo se sustituye el transporte de red. Se conservan cabeceras, JSON, dependencias,
validación de FastAPI y respuesta del proveedor real. No se comparten sesiones ni modelos.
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
    def __init__(self):
        self.procesos = {}
        self.servicios = {
            settings.dictaminacion_url: "dictaminacion",
            settings.formalizacion_seguimiento_url: "formalizacion-seguimiento",
            settings.metricas_cierre_url: "metricas-cierre",
        }

    def enviar(self, origen, ruta, cuerpo, cabeceras):
        servicio = self.servicios[origen]
        if servicio not in self.procesos:
            directorio = RAIZ / "services" / servicio
            self.procesos[servicio] = Popen(
                ["uv", "run", "--directory", str(directorio), "--no-sync", "python",
                 str(RAIZ / "infra" / "pruebas" / "proveedor.py")],
                stdin=PIPE, stdout=PIPE, text=True, encoding="utf-8",
                env={**os.environ, "PYTHONPATH": str(directorio), "UV_PROJECT_ENVIRONMENT": sys.prefix,
                     "INTERNO_TOKEN": settings.interno_token, "PYTHONDONTWRITEBYTECODE": "1"},
            )
        proceso = self.procesos[servicio]
        proceso.stdin.write(json.dumps([ruta, cuerpo.decode(), cabeceras]) + "\n")
        proceso.stdin.flush()
        respuesta = proceso.stdout.readline()
        assert respuesta, f"Se detuvo el proveedor {servicio}"
        estado, texto = json.loads(respuesta)
        return estado, texto.encode()

    def cerrar(self):
        for proceso in self.procesos.values():
            proceso.stdin.close()
            proceso.stdout.close()
            assert proceso.wait(timeout=15) == 0


@pytest.fixture(scope="session")
def proveedores():
    servidores = Proveedores()
    yield servidores
    servidores.cerrar()


@pytest.fixture(autouse=True)
def transporte_aislado(monkeypatch, proveedores):
    monkeypatch.setattr(http, "enviar", proveedores.enviar)
