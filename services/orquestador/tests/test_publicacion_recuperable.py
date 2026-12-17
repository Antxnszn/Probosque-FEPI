"""Recuperación persistente de la publicación de listas entre dos servicios."""

import asyncio
import json

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.db as base
from app.modelos import Base, Cuenta, OperacionPublicacion
from app.publicaciones import publicar_con_recuperacion
from app.reenvio import Servicio

CUERPO = {"programa": "CC", "renglones": [{"solicitud_id": 1}], "sesion": "S-1", "acuerdo": "A-1"}


@pytest.fixture
def sesiones(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(base, "SessionLocal", fabrica)
    yield fabrica
    engine.dispose()


def dobles(monkeypatch):
    llamadas = {"expediente": [], "convocatorias": []}
    aplicadas = {"expediente": set(), "convocatorias": set()}
    fallos = {"convocatorias": 0, "expediente": 0}

    async def solicitar(self, method, ruta, cuenta, cuerpo=None, archivos=None, params=None, *, espera=60, operacion_id=""):
        if self is Servicio.EXPEDIENTE:
            llamadas["expediente"].append(operacion_id)
            if fallos["expediente"]:
                fallos["expediente"] -= 1
                return httpx.Response(503, json={"detail": "sin servicio"})
            if operacion_id not in aplicadas["expediente"]:
                aplicadas["expediente"].add(operacion_id)
            return httpx.Response(200, json={"programa": "CC", "pdf_base64": "UERG"})
        llamadas["convocatorias"].append(operacion_id)
        if fallos["convocatorias"]:
            fallos["convocatorias"] -= 1
            raise httpx.ConnectError("sin servicio")
        if operacion_id not in aplicadas["convocatorias"]:
            aplicadas["convocatorias"].add(operacion_id)
        return httpx.Response(200, json={"aplicada": operacion_id in aplicadas["convocatorias"]})

    monkeypatch.setattr(Servicio, "solicitar", solicitar)
    return llamadas, aplicadas, fallos


def cuenta():
    return Cuenta(id=1, clase="personal", puesto="comite", activo=True)


def test_fallo_antes_del_commit_de_expediente_no_avanza(sesiones, monkeypatch):
    llamadas, _, fallos = dobles(monkeypatch)
    fallos["expediente"] = 1
    respuesta = asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"))
    assert respuesta.status_code == 503
    assert llamadas["convocatorias"] == []
    with sesiones() as db:
        assert db.query(OperacionPublicacion).one().estado == "pendiente"


def test_reanuda_despues_de_expediente_y_antes_de_convocatorias(sesiones, monkeypatch):
    llamadas, _, fallos = dobles(monkeypatch)
    fallos["convocatorias"] = 1
    primera = asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"))
    assert primera.status_code == 503
    segunda = asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"))
    assert segunda.status_code == 200
    assert len(llamadas["expediente"]) == 1, "Expediente no se repite después de confirmar"
    assert len(llamadas["convocatorias"]) == 2
    assert llamadas["expediente"][0] == llamadas["convocatorias"][0] == llamadas["convocatorias"][1]


def test_respuesta_perdida_y_repeticion_no_reejecutan(sesiones, monkeypatch):
    llamadas, _, _ = dobles(monkeypatch)
    assert asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC")).status_code == 200
    assert asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC")).status_code == 200
    assert len(llamadas["expediente"]) == 1
    assert len(llamadas["convocatorias"]) == 1


def test_dos_solicitudes_concurrentes_comparten_la_operacion(sesiones, monkeypatch):
    llamadas, aplicadas, _ = dobles(monkeypatch)

    async def dos():
        return await asyncio.gather(
            publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"),
            publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"),
        )

    respuestas = asyncio.run(dos())
    assert all(respuesta.status_code == 200 for respuesta in respuestas)
    assert set(llamadas["expediente"]) == set(llamadas["convocatorias"])
    assert len(aplicadas["expediente"]) == 1
    assert len(aplicadas["convocatorias"]) == 1
    with sesiones() as db:
        assert db.query(OperacionPublicacion).one().estado == "completado"


def test_el_estado_sobrevive_a_una_sesion_nueva(sesiones, monkeypatch):
    llamadas, _, fallos = dobles(monkeypatch)
    fallos["convocatorias"] = 1
    asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"))
    with sesiones() as db:
        operacion = db.query(OperacionPublicacion).one()
        assert operacion.estado == "expediente_confirmado"
        assert json.loads(operacion.respuesta_expediente)["pdf_base64"] == "UERG"
    asyncio.run(publicar_con_recuperacion(7, CUERPO, cuenta(), "CC"))
    assert len(llamadas["expediente"]) == 1
