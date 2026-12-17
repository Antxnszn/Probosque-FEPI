"""Servidor ASGI de prueba para un único servicio, ejecutado desde su propio proyecto uv."""

import json
import sys

from fastapi.testclient import TestClient

from app.main import app
from app.infraestructura.base_datos import Base, engine

if engine.url.get_backend_name() == "sqlite":
    # Aislamiento local: el proceso real usa una base SQLite propia, nunca la principal.
    Base.metadata.create_all(engine)


def atender():
    with TestClient(app) as cliente:
        for linea in sys.stdin:
            ruta, cuerpo, cabeceras = json.loads(linea)
            respuesta = cliente.post(ruta, content=cuerpo.encode("utf-8"), headers=cabeceras)
            print(json.dumps([respuesta.status_code, respuesta.text]), flush=True)


if __name__ == "__main__":
    atender()
