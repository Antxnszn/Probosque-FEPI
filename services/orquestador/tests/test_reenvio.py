"""Contratos de navegación entre el navegador, el Orquestador y los servicios internos."""

import re

import httpx
import pytest
from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual
from fastapi.testclient import TestClient

BASE = "/api/tramite/v1"


def cuenta(monkeypatch, puesto, clase="personal"):
    monkeypatch.setitem(
        app.dependency_overrides,
        cuenta_actual,
        lambda: Cuenta(id=42, puesto=puesto, clase=clase, activo=True),
    )


def test_creacion_comparte_traza_y_usa_vigencia_del_propietario(monkeypatch):
    cuenta(monkeypatch, "solicitante", "solicitante")
    trazas = []
    cuerpo = {"convocatoria_id": 7, "programa": "PS"}
    familia = {"estado": "publicada", "lectura": "Recepción abierta", "programas": [{"clave": "PS"}]}

    async def simular(self, metodo, url, headers, **opciones):
        assert headers["X-Usuario-Id"] == "42"
        trazas.append(headers["X-Request-ID"])
        if metodo == "GET":
            assert "X-Fecha-Operacion" in headers
            assert url.endswith("/convocatorias/7")
            return httpx.Response(200, json=familia)
        assert "X-Fecha-Operacion" not in headers
        assert opciones == {"json": cuerpo}
        return httpx.Response(201, json={"id": 17})

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    with TestClient(app) as cliente:
        respuesta = cliente.post(
            BASE + "/solicitudes", json=cuerpo, headers={"X-Request-ID": "a" * 32, "X-Usuario-Id": "666"}
        )
        traza = respuesta.headers["X-Request-ID"]
        assert traza != "a" * 32 and re.fullmatch("[a-f0-9]{32}", traza)
        assert trazas == [traza, traza]
        assert respuesta.status_code == 201 and respuesta.json() == {"id": 17}
        familia["lectura"] = "Recepción cerrada"
        cerrada = cliente.post(BASE + "/solicitudes", json=cuerpo)
        assert cerrada.status_code == 422 and "recepción" in cerrada.json()["detail"]
        assert trazas[-1] != traza and len(trazas) == 3
        del familia["lectura"]
        assert cliente.post(BASE + "/solicitudes", json=cuerpo).status_code == 502
        assert len(trazas) == 4


@pytest.mark.parametrize("estado", [204, 409, 422, 502, 503])
def test_distingue_rechazo_transporte_json_y_vacio(monkeypatch, estado):
    cuenta(monkeypatch, "convocatorias")
    error = {"detail": [{"campo": "programa"}], "codigo": "cod"}

    async def simular(self, metodo, url, **opciones):
        if estado == 503:
            raise httpx.ReadTimeout("detalle de red privado")
        if estado == 502:
            return httpx.Response(200, content=b"malformado", headers={"content-type": "application/json"})
        if estado == 204:
            return httpx.Response(204, headers={"content-type": "application/json"})
        return httpx.Response(estado, json=error)

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    respuesta = TestClient(app).delete(BASE + "/convocatorias/7")
    assert respuesta.status_code == estado
    if estado in {409, 422}:
        assert respuesta.json() == error
    elif estado == 204:
        assert not respuesta.content
    elif estado == 503:
        assert respuesta.json() == {"detail": "Convocatorias no responde: ReadTimeout"}
    else:
        assert respuesta.json() == {"detail": "Respuesta interna sin JSON válido"}


def test_anexo_y_descarga_conservan_partes_nombre_y_bytes(monkeypatch):
    cuenta(monkeypatch, "convocatorias")
    datos = {"tipo": "formato", "nombre": "Formato", "programa": "PSA"}
    pdf = b"%PDF-1.4\n\x00\xff"
    archivo = ("prueba.pdf", pdf, "application/pdf")
    nombre = 'attachment; filename="prueba.pdf"'

    async def simular(self, metodo, url, **opciones):
        if metodo == "POST":
            subida = dict(opciones["files"])
            assert subida.pop("archivo") == archivo
            assert subida == {k: (None, v) for k, v in datos.items()}
            return httpx.Response(201, json={"anexos": [4]})
        return httpx.Response(
            200, content=pdf, headers={"content-disposition": nombre, "content-type": "application/pdf"}
        )

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    with TestClient(app) as cliente:
        base = BASE + "/convocatorias/7/anexos"
        subida = cliente.post(base, data=datos, files={"archivo": archivo})
        assert subida.status_code == 201 and subida.json() == {"anexos": [4]}
        descarga = cliente.get(base + "/4/archivo")
        assert descarga.headers["content-disposition"] == nombre
        assert descarga.headers["content-type"] == "application/pdf"
        assert descarga.content == pdf
