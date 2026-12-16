"""Cálculo previo, sin generar pedidos ni aplicar el saldo de la partida."""

from dataclasses import asdict, replace

import pytest
from app.infraestructura.configuracion import settings
from app.general.cotizaciones import SolicitudCotizacion
from app.main import app
from app.programas.ministraciones import pago_de
from fastapi.testclient import TestClient

cliente = TestClient(app)
ruta = "/interno/v1/cotizaciones"
cabeceras = {"X-Interno": settings.interno_token, "X-Clase": "servicio", "X-Puesto": "expediente-digital"}
base = SolicitudCotizacion(1, "CC", 10.0, {}, [], False, None, None)


def cotizar(programa, **valores):
    return pago_de(programa).cotizar(replace(base, programa=programa, **valores))


@pytest.mark.parametrize(
    "programa,datos,importe,modalidad",
    [
        ("CC", {"hectareas": 200.1, "cantidades": {"reforestacion": 20}}, 400000, "Reforestación"),
        ("CC", {"hectareas": None}, None, "N/A"),
        ("PSA", {"cuenca_alta": 50.0, "cuenca_media": 50.0}, None, "N/A"),
        ("PSA", {"cuenca_alta": 50.0, "cuenca_media": 50.1}, 15000, "N/A"),
        ("PSA", {"cuenca_alta": 51.0, "cuenca_media": 99.0, "tiene_certificado": True}, 36000, "N/A"),
        (
            "RHF",
            {"cantidades": {"modalidad_dos": 10, "preservacion_2025": 10}},
            85000,
            "Modalidad dos, Preservación",
        ),
        (
            "PS",
            {"cantidades": {"comercial": 10, "superficie_navidad": 10}},
            50000,
            "Establecimiento, Navidad",
        ),
        ("PS", {"cantidades": {"superficie_navidad": 10}}, 0, "Navidad"),
        ("MFS", {"hectareas": 7, "marcas": ["etf_maderable"]}, None, "Estudio maderable"),
        ("MFS", {"hectareas": 95, "marcas": ["etf_maderable"]}, 30000, "Estudio maderable"),
        ("MFS", {"hectareas": 250, "marcas": ["etf_maderable"]}, 65000, "Estudio maderable"),
        (
            "MFS",
            {"hectareas": 251, "marcas": ["etf_maderable", "etf_pmf", "fsc_cadena"]},
            315000,
            "Estudio maderable, Estudio no maderable, Certificación",
        ),
    ],
)
def test_cotizacion_por_programa(programa, datos, importe, modalidad):
    resultado = cotizar(programa, **datos)
    assert (resultado.monto, resultado.modalidad) == (importe, modalidad)
    assert resultado.detalle


def test_prorrateo_de_la_lista_conserva_importe_sin_redondear_a_pesos():
    resultado = cotizar("RHF", hectareas=1.0, cantidades={"modalidad_uno": 1.0, "modalidad_dos": 2.0})
    assert resultado.monto == 30000 / 3 + (2 / 3) * 14000
    assert "0.33 ha" in resultado.detalle and "0.67 ha" in resultado.detalle


def test_lote_con_referencias_unicas_emisor_y_programa_conocidos():
    datos = asdict(base)
    assert cliente.post(ruta, json=[datos]).status_code == 401
    assert cliente.post(ruta, json=[datos], headers={**cabeceras, "X-Puesto": "otro"}).status_code == 403
    for invalido in [
        datos,
        {**datos, "referencia": 2, "programa": "otro"},
        {**datos, "referencia": 2, "hectareas": "NaN"},
    ]:
        assert cliente.post(ruta, json=[datos, invalido], headers=cabeceras).status_code == 422
    respuesta = cliente.post(
        ruta, json=[datos, {**datos, "referencia": 2, "programa": "PSA"}], headers=cabeceras
    )
    assert [(r["referencia"], r["monto"]) for r in respuesta.json()] == [(1, 20000), (2, None)]
