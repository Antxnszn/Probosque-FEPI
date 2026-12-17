"""Destinos explícitos del transporte del Orquestador."""

import asyncio

import httpx
import pytest

from app.config import settings
from app.modelos import Cuenta
from app.reenvio import Servicio

DESTINOS = [
    (Servicio.CONVOCATORIAS, settings.convocatorias_url),
    (Servicio.DICTAMINACION, settings.dictaminacion_url),
    (Servicio.EXPEDIENTE, settings.expediente_digital_url),
    (Servicio.FORMALIZACION, settings.formalizacion_seguimiento_url),
    (Servicio.METRICAS, settings.metricas_cierre_url),
]


def capturar(monkeypatch):
    visto = {}

    async def simular(self, metodo, url, headers, **opciones):
        visto.update(metodo=metodo, url=url, headers=headers, opciones=opciones)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    return visto


@pytest.mark.parametrize(("destino", "origen"), DESTINOS)
def test_cada_destino_usa_su_origen(monkeypatch, destino, origen):
    visto = capturar(monkeypatch)
    cuenta = Cuenta(id=7, clase="personal", puesto="unidad_juridica", delegacion="Toluca", activo=True)
    respuesta = asyncio.run(destino.solicitar("GET", "/interno/v1/salud", cuenta))
    assert respuesta.status_code == 200
    assert visto["metodo"] == "GET"
    assert visto["url"] == origen + "/interno/v1/salud"
    assert visto["headers"]["X-Usuario-Id"] == "7"
    assert visto["headers"]["X-Puesto"] == "unidad_juridica"
    assert visto["headers"]["X-Delegacion"] == "Toluca"


@pytest.mark.parametrize(("destino", "_origen"), DESTINOS)
def test_la_fecha_de_operacion_solo_viaja_a_convocatorias(monkeypatch, destino, _origen):
    visto = capturar(monkeypatch)
    asyncio.run(destino.solicitar("GET", "/interno/v1/salud", None))
    assert ("X-Fecha-Operacion" in visto["headers"]) is (destino is Servicio.CONVOCATORIAS)


@pytest.mark.parametrize(("destino", "_origen"), DESTINOS)
def test_identidad_de_servicio_se_declara_sin_confiar_en_el_navegador(monkeypatch, destino, _origen):
    visto = capturar(monkeypatch)
    cuenta = Cuenta(id=7, clase="personal", puesto="unidad_juridica", activo=True)
    asyncio.run(destino.solicitar("POST", "/interno/v1/salud", cuenta, {"a": 1}, servicio=True))
    assert visto["headers"]["X-Clase"] == "servicio"
    assert visto["headers"]["X-Puesto"] == "orquestador"
    assert visto["headers"]["X-Usuario-Id"] == "0"
    assert visto["headers"]["X-Delegacion"] == ""
    assert visto["opciones"]["json"] == {"a": 1}


def test_alias_de_reenvio_de_los_cinco_destinos():
    from app import reenvio

    assert reenvio.reenviar.__self__ is Servicio.CONVOCATORIAS
    assert reenvio.pedir.__self__ is Servicio.EXPEDIENTE
    assert reenvio.reenviar_dictaminacion.__self__ is Servicio.DICTAMINACION
    assert reenvio.reenviar_formalizacion.__self__ is Servicio.FORMALIZACION
    assert reenvio.reenviar_metricas.__self__ is Servicio.METRICAS
