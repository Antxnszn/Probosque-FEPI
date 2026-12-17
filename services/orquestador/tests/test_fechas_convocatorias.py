from datetime import date

import httpx
import pytest
from app.config import settings
from app.main import app
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("dia", "esperado"),
    [
        (date(2026, 1, 9), "Recepción próxima"),
        (date(2026, 1, 10), "Recepción abierta"),
        (date(2026, 1, 20), "Recepción abierta"),
        (date(2026, 1, 21), "Recepción cerrada"),
    ],
)
def test_hu04_c3_fecha_operacion_y_limites(monkeypatch, dia, esperado):
    monkeypatch.setattr(settings, "fecha_operacion", dia)

    async def convocatorias(self, metodo, url, **opciones):
        assert opciones["headers"]["X-Fecha-Operacion"] == dia.isoformat()
        return httpx.Response(200, json=[{"estado": "publicada", "lectura": esperado}])

    monkeypatch.setattr(httpx.AsyncClient, "request", convocatorias)
    respuesta = TestClient(app).get(
        "/api/tramite/v1/convocatorias", headers={"X-Fecha-Operacion": "2029-04-05"}
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == [{"estado": "publicada", "lectura": esperado}]
