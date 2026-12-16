import httpx
from fastapi.testclient import TestClient

from app.main import app


def test_catalogo_anonimo_no_es_una_lista_de_convocatorias(monkeypatch):
    programas = [{"clave": clave, "nombre": clave} for clave in ("CC", "PSA", "RHF", "PS", "MFS")]

    async def respuesta(self, metodo, url, **opciones):
        assert metodo == "GET" and url.endswith("/interno/v1/programas")
        assert opciones["headers"]["X-Usuario-Id"] == "0"
        return httpx.Response(200, json=programas)

    monkeypatch.setattr(httpx.AsyncClient, "request", respuesta)
    respuesta = TestClient(app, raise_server_exceptions=False).get("/api/tramite/v1/programas")
    assert respuesta.status_code == 200
    assert respuesta.json() == programas
