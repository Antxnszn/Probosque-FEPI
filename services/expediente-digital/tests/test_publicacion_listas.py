"""Pruebas del contrato Comité → Dictaminación y de la transacción documental y presupuestal."""

import base64

import pytest
from sqlalchemy import select

from app.infraestructura.clientes import http
from app.infraestructura.modelos import DocumentoSolicitud, MovimientoPresupuesto, ResolucionComite, Solicitud
from test_comite import entorno as entorno, headers

RUTA = "/interno/v1/comite/convocatorias/1/publicar-listas"


def publicar(cliente, programa="CC", puesto="comite", operacion="", **cambios):
    datos = {
        "programa": programa, "sesion": "S1", "acuerdo": "A1", "fecha": "2026-06-02",
        "renglones": [{"solicitud_id": 1, "corte": "beneficiario", "monto": "1200", "superficie": "1"},
                      {"solicitud_id": 2, "corte": "no_factible"}],
        **cambios,
    }
    cabeceras = headers(puesto)
    if operacion:
        cabeceras["X-Operacion-ID"] = operacion
    return cliente.post(RUTA, headers=cabeceras, json=datos)


def estado(Session, temporal):
    with Session() as db:
        return {
            "actos": [(r.solicitud_id, r.resultado, r.vigente) for r in db.scalars(select(ResolucionComite).order_by(ResolucionComite.id))],
            "libro": [(m.programa, m.tipo, m.monto, m.detalle) for m in db.scalars(select(MovimientoPresupuesto))],
            "documentos": [d.id for d in db.scalars(select(DocumentoSolicitud))],
            "archivos": {f: f.read_bytes() for f in temporal.rglob("*") if f.is_file()},
        }


@pytest.mark.parametrize("programa", ["CC", "PSA", "RHF", "PS", "MFS"])
def test_publicacion_se_registra_una_vez_y_respeta_historial(entorno, programa):
    cliente, Session, temporal = entorno
    with Session() as db:
        for solicitud in db.scalars(select(Solicitud)):
            solicitud.programa = programa
            solicitud.validacion_superficie = {"dictamen_superficie": {"superficie_factible": "1"}}
        db.commit()
    assert publicar(cliente, programa, "area_tecnica").status_code == 403
    respuesta = publicar(cliente, programa)
    assert respuesta.status_code == 200, respuesta.text
    assert base64.b64decode(respuesta.json()["pdf_base64"]).startswith(b"%PDF-")
    assert len(respuesta.json()["beneficiarios"]) == len(respuesta.json()["no_factibles"]) == 1
    despues = estado(Session, temporal)
    assert despues["libro"] == [(programa, "lista_publicada", 1200, {"solicitudes": {"1": 1200}})]
    assert despues["actos"] == [(1, "aprobada", True), (2, "no_aprobada", True)]
    assert len(despues["archivos"]) == len(despues["documentos"]) == 2
    assert publicar(cliente, programa).status_code == 409
    cambio = dict(tipo="reasignacion", acuerdo="A2", sesion="S2", motivo="Cambio", renglones=[
        {"solicitud_id": 1, "corte": "espera", "lugar": 1}])
    if programa in {"RHF", "MFS"}:
        assert publicar(cliente, programa, **cambio).status_code == 409
    assert estado(Session, temporal) == despues
    movida = publicar(cliente, programa, audiencia=True, **cambio)
    assert movida.status_code == 200, movida.text
    final = estado(Session, temporal)
    assert final["actos"] == [(1, "aprobada", False), (2, "no_aprobada", True), (1, "lista_espera", True)]
    assert final["libro"] == despues["libro"]  # La regla actual no infiere una liberación.


def test_rechazar_lote_no_deja_pdfs_ni_movimientos(entorno, monkeypatch):
    cliente, Session, temporal = entorno
    antes = estado(Session, temporal)
    tope = publicar(cliente)
    assert tope.status_code == 422 and "superficie publicada" in tope.json()["detail"]
    assert publicar(cliente, "MFS").status_code == 422
    assert publicar(cliente, renglones=[{"solicitud_id": 999, "corte": "espera"}]).status_code == 404
    assert publicar(cliente, renglones=[{"solicitud_id": 2, "corte": "beneficiario"}]).status_code == 409
    invalida = [{"solicitud_id": 1, "corte": "beneficiario", "monto": "NaN"}]
    assert publicar(cliente, renglones=invalida).status_code == 422
    assert estado(Session, temporal) == antes
    monkeypatch.setattr(http, "enviar", lambda *args: (503, b""))
    assert publicar(cliente).status_code == 503
    assert estado(Session, temporal) == antes


def test_la_operacion_repetida_devuelve_lo_confirmado_sin_duplicar(entorno):
    cliente, Session, temporal = entorno
    with Session() as db:
        for solicitud in db.scalars(select(Solicitud)):
            solicitud.programa = "CC"
            solicitud.validacion_superficie = {"dictamen_superficie": {"superficie_factible": "1"}}
        db.commit()
    primera = publicar(cliente, operacion="op-publicacion-0001")
    assert primera.status_code == 200, primera.text
    antes = estado(Session, temporal)
    segunda = publicar(cliente, operacion="op-publicacion-0001")
    assert segunda.status_code == 200
    assert segunda.json() == primera.json()
    assert estado(Session, temporal) == antes
