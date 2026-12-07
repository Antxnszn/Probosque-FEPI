from datetime import date
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.db import Base, sesion
from app.main import app
from app.modelos import Solicitud

PDF = b'%PDF-1.4\n%%EOF'


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)

    @event.listens_for(engine, 'connect')
    def foreign_keys(conexion, _):
        conexion.execute('PRAGMA foreign_keys=ON')

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        db.add_all([
            Solicitud(cuenta_id=1, convocatoria_id=1, programa='PS', nombre_solicitante='Carmen Ruiz', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=2, convocatoria_id=1, programa='CC', nombre_solicitante='Diego Nava', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
        ])
        db.commit()

    def db_prueba():
        with Session() as db:
            yield db

    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def cabecera(puesto, usuario, clase='personal'):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': usuario, 'X-Clase': clase, 'X-Puesto': puesto}


def formalizar(cliente, identificador):
    cliente.post(
        f'/interno/v1/comite/solicitudes/{identificador}/resolucion',
        headers=cabecera('comite', '7'),
        data={'resultado': 'aprobada', 'numero_sesion': 'S-1', 'acuerdo': 'A-1', 'fecha_resolucion': date.today().isoformat(), 'motivo': 'Fundamento', 'observaciones': ''},
        files={'archivo': ('acuerdo.pdf', BytesIO(PDF), 'application/pdf')},
    )
    return cliente.post(
        f'/interno/v1/finanzas/solicitudes/{identificador}/contrato',
        headers=cabecera('administracion_finanzas', '4'),
        data={'formalizado': 'si', 'clabe': '012345678901234567'},
        files=[
            ('compromisos', (None, 'Conservar la superficie del contrato.')),
            ('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf')),
            ('metas', ('metas.pdf', BytesIO(PDF), 'application/pdf')),
        ],
    )


def subir(cliente, identificador, clave, contenido=PDF):
    archivos = [('archivo', ('verificacion.pdf', BytesIO(contenido), 'application/pdf'))] if contenido is not None else []
    return cliente.post(
        f'/interno/v1/seguimiento/solicitudes/{identificador}/verificacion',
        headers=cabecera('seguimiento', '8'),
        data={'clave': clave},
        files=archivos,
    )


def test_la_verificacion_solo_acepta_el_archivo_del_programa(entorno):
    cliente = entorno
    assert subir(cliente, 1, 'fo_pb_510').status_code == 404
    assert formalizar(cliente, 1).status_code == 201
    assert formalizar(cliente, 2).status_code == 201
    assert subir(cliente, 1, 'minuta').status_code == 422
    assert cliente.post(
        '/interno/v1/seguimiento/solicitudes/1/verificacion',
        headers=cabecera('administracion_finanzas', '4'),
        data={'clave': 'fo_pb_510'},
        files=[('archivo', ('verificacion.pdf', BytesIO(PDF), 'application/pdf'))],
    ).status_code == 403
    assert subir(cliente, 1, 'fo_pb_510', contenido=b'no').status_code == 422
    primera = subir(cliente, 1, 'fo_pb_510')
    assert primera.status_code == 200
    assert primera.json()['estado'] == 'formalizada'
    assert [pieza['clave'] for pieza in primera.json()['verificacion']] == ['fo_pb_510', 'fo_pb_511']
    assert primera.json()['verificacion'][0]['documento_id']
    assert primera.json()['verificacion'][1]['documento_id'] is None
    otro = b'%PDF-1.4\nsegundo\n%%EOF'
    segunda = subir(cliente, 1, 'fo_pb_510', contenido=otro)
    archivo_id = segunda.json()['verificacion'][0]['documento_id']
    descarga = cliente.get(f'/interno/v1/solicitudes/1/archivos/{archivo_id}', headers=cabecera('seguimiento', '8'))
    assert descarga.status_code == 200
    assert b'segundo' in descarga.content
    acta = subir(cliente, 1, 'fo_pb_511')
    assert acta.json()['verificacion'][1]['documento_id']
    minuta = subir(cliente, 2, 'minuta')
    assert minuta.status_code == 200
    assert [pieza['clave'] for pieza in minuta.json()['verificacion']] == ['minuta']
    vista = cliente.get('/interno/v1/solicitudes/1', headers=cabecera('solicitante', '1', 'solicitante'))
    assert vista.status_code == 200
    assert [pieza['titulo'] for pieza in vista.json()['verificacion'] if pieza['documento_id']] == ['Verificación FO-PB-510', 'Acta FO-PB-511']
