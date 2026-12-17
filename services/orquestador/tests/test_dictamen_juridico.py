"""Enrutamiento e idempotencia del dictamen jurídico en el Orquestador."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual

BASE = "/api/tramite/v1"
CONTEXTO = {
    "solicitud_id": 3,
    "programa": "CC",
    "estado": "recibida",
    "version": 0,
    "dictamen": "",
    "revision": [{"archivo_id": 11, "borrador": {"version": 2}}],
    "documentos": [{"archivo_id": 11, "titulo": "Identificación", "version": 2}],
    "folio": "PB-0003",
    "nombre_solicitante": "Persona Sintética",
}
ACTO = {
    "solicitud_id": 3,
    "programa": "CC",
    "marca": "procedente",
    "estado": "dictaminada_juridico",
    "criterio": "Elegibilidad",
    "revision": [{"archivo_id": 11, "correcto": True, "nota": "", "titulo": "Identificación"}],
    "emisor": "Unidad Jurídica",
    "version": 1,
    "estado_previo": "recibida",
    "dictamen_previo": "",
    "revision_previa": [],
    "documento_estado": "pendiente",
    "documento_id": None,
    "documento_ruta": "",
    "documento_huella": "",
    "origen": "acto",
    "revertido": False,
    "creado_en": None,
    "actualizado_en": None,
}
SOLICITUD = {"id": 3, "estado": "dictaminada_juridico", "dictamen_juridico": "procedente"}


def cuenta(monkeypatch, puesto="unidad_juridica", clase="personal"):
    monkeypatch.setitem(
        app.dependency_overrides,
        cuenta_actual,
        lambda: Cuenta(id=42, puesto=puesto, clase=clase, activo=True, nombre="Unidad Jurídica"),
    )


def test_saga_dirige_la_escritura_a_dictaminacion(monkeypatch):
    cuenta(monkeypatch)
    llamadas = []

    async def simular(self, metodo, url, headers, **opciones):
        llamadas.append((metodo, url, headers, opciones))
        if url.endswith("/dictamen-juridico/contexto"):
            return httpx.Response(200, json=CONTEXTO)
        if url.endswith("/interno/v1/dictamenes-juridicos"):
            return httpx.Response(200, json=ACTO)
        if url.endswith("/dictamen-juridico/proyeccion"):
            return httpx.Response(200, json={
                "solicitud": SOLICITUD,
                "proyeccion": {"documento_id": 55, "documento_ruta": "d.pdf", "documento_huella": "h" * 64},
            })
        if url.endswith("/documento"):
            return httpx.Response(200, json={**ACTO, "documento_estado": "confirmado"})
        if url.endswith("/solicitudes/3") and metodo == "GET":
            return httpx.Response(200, json=SOLICITUD)
        raise AssertionError(url)

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    with TestClient(app) as cliente:
        respuesta = cliente.post(
            BASE + "/solicitudes/3/dictamen-juridico",
            data={"procede": "procedente", "documentos": '[{"archivo_id": 11, "correcto": true, "version": 2}]'},
        )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == SOLICITUD
    rutas = [url for _, url, _, _ in llamadas]
    assert rutas[0].endswith("/dictamen-juridico/contexto")
    assert rutas[1].endswith("/interno/v1/dictamenes-juridicos")
    assert rutas[2].endswith("/dictamen-juridico/proyeccion")
    assert rutas[3].endswith("/dictamenes-juridicos/3/documento")
    _, _, cabeceras_acto, _ = llamadas[1]
    assert cabeceras_acto["X-Clase"] == "personal" and cabeceras_acto["X-Puesto"] == "unidad_juridica"
    _, _, cabeceras_documento, _ = llamadas[3]
    assert cabeceras_documento["X-Clase"] == "servicio" and cabeceras_documento["X-Puesto"] == "orquestador"


def test_reintento_mantiene_la_operacion_y_no_duplica(monkeypatch):
    cuenta(monkeypatch)
    operaciones = []
    proyecciones = []

    async def simular(self, metodo, url, headers, **opciones):
        if url.endswith("/contexto"):
            return httpx.Response(200, json=CONTEXTO)
        if url.endswith("/interno/v1/dictamenes-juridicos"):
            operaciones.append(headers["X-Operacion-ID"])
            return httpx.Response(200, json=ACTO)
        if url.endswith("/proyeccion"):
            proyecciones.append(opciones["json"])
            if len(proyecciones) == 1:
                return httpx.Response(503, json={"detail": "Base ocupada"})
            return httpx.Response(200, json={
                "solicitud": SOLICITUD,
                "proyeccion": {"documento_id": 55, "documento_ruta": "d.pdf", "documento_huella": "h" * 64},
            })
        if url.endswith("/documento"):
            return httpx.Response(200, json=ACTO)
        if url.endswith("/solicitudes/3") and metodo == "GET":
            return httpx.Response(200, json=SOLICITUD)
        raise AssertionError(url)

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    datos = {"procede": "procedente", "documentos": "[]"}
    with TestClient(app) as cliente:
        primera = cliente.post(BASE + "/solicitudes/3/dictamen-juridico", data=datos)
        segunda = cliente.post(BASE + "/solicitudes/3/dictamen-juridico", data=datos)
    assert primera.status_code == 503
    assert segunda.status_code == 200
    assert len(operaciones) == 2 and operaciones[0] == operaciones[1]
    assert proyecciones[0] == proyecciones[1]
    assert proyecciones[0]["operacion_id"] == operaciones[0]


def test_permisos_y_rechazo_del_propietario(monkeypatch):
    cuenta(monkeypatch, puesto="area_tecnica")
    llamadas = []

    async def sin_llamadas(self, metodo, url, headers, **opciones):
        llamadas.append(url)
        return httpx.Response(500)

    monkeypatch.setattr(httpx.AsyncClient, "request", sin_llamadas)
    with TestClient(app) as cliente:
        assert cliente.post(BASE + "/solicitudes/3/dictamen-juridico", data={"procede": "procedente"}).status_code == 403
    assert llamadas == []

    cuenta(monkeypatch)

    async def rechazar(self, metodo, url, headers, **opciones):
        if url.endswith("/contexto"):
            return httpx.Response(200, json=CONTEXTO)
        if url.endswith("/interno/v1/dictamenes-juridicos"):
            return httpx.Response(409, json={"detail": "La solicitud ya tiene un dictamen jurídico vigente"})
        raise AssertionError(url)

    monkeypatch.setattr(httpx.AsyncClient, "request", rechazar)
    with TestClient(app) as cliente:
        respuesta = cliente.post(BASE + "/solicitudes/3/dictamen-juridico", data={"procede": "procedente"})
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == "La solicitud ya tiene un dictamen jurídico vigente"


@pytest.mark.parametrize("documentos", ["no es json", "{}"])
def test_cuerpo_de_documentos_invalido(monkeypatch, documentos):
    cuenta(monkeypatch)
    with TestClient(app) as cliente:
        respuesta = cliente.post(
            BASE + "/solicitudes/3/dictamen-juridico",
            data={"procede": "procedente", "documentos": documentos},
        )
    assert respuesta.status_code == 422


CONTEXTO_TECNICO = {
    "solicitud_id": 3, "programa": "CC", "estado": "dictaminada_juridico", "juridico": "procedente",
    "version": 0, "dictamen": "", "declarada": "10", "comprobada": "9", "validacion_superficie": {},
}
ACTO_TECNICO = {
    "solicitud_id": 3, "programa": "CC", "marca": "factible", "estado": "dictaminada_tecnico",
    "gabinete": {}, "superficie": "9", "justificacion": "", "fundamentacion": "Fundamento",
    "excepciones": "", "emisor": "Área técnica", "version": 1, "estado_previo": "dictaminada_juridico",
    "dictamen_previo": "", "datos_previos": {}, "documento_estado": "pendiente", "documento_id": None,
    "documento_ruta": "", "documento_huella": "", "origen": "acto", "responsable_id": 42, "revertido": False,
    "creado_en": None, "actualizado_en": None,
}
SOLICITUD_TECNICA = {"id": 3, "estado": "dictaminada_tecnico", "dictamen_tecnico": "factible"}


def test_saga_tecnica_enruta_y_confirma(monkeypatch):
    cuenta(monkeypatch, "area_tecnica")
    llamadas = []

    async def simular(self, metodo, url, headers, **opciones):
        llamadas.append((metodo, url, headers, opciones))
        if url.endswith("/dictamen-tecnico/contexto"):
            return httpx.Response(200, json=CONTEXTO_TECNICO)
        if url.endswith("/interno/v1/dictamenes-tecnicos"):
            return httpx.Response(200, json=ACTO_TECNICO)
        if url.endswith("/dictamen-tecnico/proyeccion"):
            return httpx.Response(200, json={
                "solicitud": SOLICITUD_TECNICA,
                "proyeccion": {"documento_id": 77, "documento_ruta": "t.pdf", "documento_huella": "t" * 64},
            })
        if url.endswith("/documento"):
            return httpx.Response(200, json={**ACTO_TECNICO, "documento_estado": "confirmado"})
        if url.endswith("/solicitudes/3") and metodo == "GET":
            return httpx.Response(200, json=SOLICITUD_TECNICA)
        raise AssertionError(url)

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    with TestClient(app) as cliente:
        respuesta = cliente.post(
            BASE + "/solicitudes/3/dictamen-tecnico",
            data={"marca": "factible", "superficie_factible": "9", "fundamentacion": "Fundamento"},
        )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == SOLICITUD_TECNICA
    rutas = [url for _, url, _, _ in llamadas]
    assert rutas[1].endswith("/interno/v1/dictamenes-tecnicos")
    assert rutas[2].endswith("/dictamen-tecnico/proyeccion")
    assert llamadas[1][2]["X-Puesto"] == "area_tecnica"
    assert llamadas[2][2]["X-Clase"] == "servicio" and llamadas[2][2]["X-Puesto"] == "orquestador"


ACTA = {"id": 1, "programa": "CC", "sesion": "S-1", "acuerdo": "A-1", "fecha": "2026-12-14",
        "asientos": [], "evaluacion": {"fecha": "14/12/2026", "votos": [], "voz": []},
        "version": 1, "revertido": False}


def test_saga_de_acta_de_comite(monkeypatch):
    cuenta(monkeypatch, "comite")
    llamadas = []
    fallos = {"materializar": 1}

    async def simular(self, metodo, url, headers, **opciones):
        llamadas.append((metodo, url, headers, opciones))
        if url.endswith("/sesiones-comite"):
            return httpx.Response(200, json=ACTA)
        if url.endswith("/acuse/materializar"):
            if fallos["materializar"]:
                fallos["materializar"] -= 1
                return httpx.Response(500, json={"detail": "Sin espacio"})
            return httpx.Response(200, content=b"%PDF-1.4 acta", headers={
                "content-type": "application/pdf",
                "content-disposition": 'inline; filename="acuse-sesion-cc.pdf"',
            })
        raise AssertionError(url)

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    cuerpo = {"programa": "CC", "sesion": "S-1", "acuerdo": "A-1", "fecha": "2026-12-14", "asientos": []}
    with TestClient(app) as cliente:
        primera = cliente.post(BASE + "/comite/acuse", json=cuerpo)
        segunda = cliente.post(BASE + "/comite/acuse", json=cuerpo)
    assert primera.status_code == 503
    assert segunda.status_code == 200 and segunda.content == b"%PDF-1.4 acta"
    assert "acuse-sesion-cc.pdf" in segunda.headers["content-disposition"]
    rutas = [url for _, url, _, _ in llamadas]
    assert rutas[0].endswith("/sesiones-comite") and rutas[1].endswith("/acuse/materializar")
    assert rutas[2].endswith("/sesiones-comite") and rutas[3].endswith("/acuse/materializar")
    assert llamadas[1][2]["X-Clase"] == "servicio" and llamadas[1][2]["X-Puesto"] == "orquestador"


def test_acta_rechaza_puesto_ajeno(monkeypatch):
    cuenta(monkeypatch, "area_tecnica")
    llamadas = []

    async def simular(self, metodo, url, headers, **opciones):
        llamadas.append(url)
        return httpx.Response(500)

    monkeypatch.setattr(httpx.AsyncClient, "request", simular)
    with TestClient(app) as cliente:
        assert cliente.post(BASE + "/comite/acuse", json={}).status_code == 403
    assert llamadas == []
