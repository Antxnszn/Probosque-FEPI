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
            Solicitud(cuenta_id=2, convocatoria_id=1, programa='CC', nombre_solicitante='Diego Nava', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=3, convocatoria_id=1, programa='PSA', nombre_solicitante='Elena Cruz', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=1, convocatoria_id=1, programa='PS', nombre_solicitante='Carmen Ruiz', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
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


def entregar(cliente, identificador, clave, usuario, contenido=PDF):
    archivos = [('archivo', ('informe.pdf', BytesIO(contenido), 'application/pdf'))] if contenido is not None else []
    return cliente.post(
        f'/interno/v1/solicitudes/{identificador}/informe',
        headers=cabecera('solicitante', usuario, 'solicitante'),
        data={'clave': clave},
        files=archivos,
    )


def marcar(cliente, identificador, marca, correccion=''):
    return cliente.post(
        f'/interno/v1/seguimiento/solicitudes/{identificador}/informe',
        headers=cabecera('seguimiento', '8'),
        data={'marca': marca, 'correccion': correccion},
    )


def test_el_informe_lo_entrega_quien_tiene_el_contrato_y_lo_marca_seguimiento(entorno):
    cliente = entorno
    assert entregar(cliente, 1, 'fo_pb_509_a', '2').status_code == 422
    assert formalizar(cliente, 1).status_code == 201
    assert formalizar(cliente, 2).status_code == 201
    assert formalizar(cliente, 3).status_code == 201
    assert entregar(cliente, 1, 'facturas', '2').status_code == 422
    assert entregar(cliente, 1, 'fo_pb_509_a', '9').status_code == 404
    assert cliente.post(
        '/interno/v1/solicitudes/1/informe',
        headers=cabecera('seguimiento', '8'),
        data={'clave': 'fo_pb_509_a'},
        files=[('archivo', ('informe.pdf', BytesIO(PDF), 'application/pdf'))],
    ).status_code == 403
    assert entregar(cliente, 1, 'fo_pb_509_a', '2', contenido=b'no').status_code == 422
    assert marcar(cliente, 1, 'aprobado').status_code == 422
    primero = entregar(cliente, 1, 'fo_pb_509_a', '2')
    assert primero.status_code == 200
    assert primero.json()['estado'] == 'formalizada'
    assert primero.json()['informe']['marca'] == ''
    assert [pieza['clave'] for pieza in primero.json()['informe']['archivos']] == ['fo_pb_509_a']
    assert primero.json()['informe']['archivos'][0]['documento_id']
    assert marcar(cliente, 1, 'otra').status_code == 422
    assert cliente.post(
        '/interno/v1/seguimiento/solicitudes/1/informe',
        headers=cabecera('administracion_finanzas', '4'),
        data={'marca': 'aprobado'},
    ).status_code == 403
    assert marcar(cliente, 1, 'pendiente').status_code == 422
    assert marcar(cliente, 1, 'pendiente', '   ').status_code == 422
    assert marcar(cliente, 1, 'pendiente', 'x' * 501).status_code == 422
    pendiente = marcar(cliente, 1, 'pendiente', 'Falta la superficie trabajada.')
    assert pendiente.status_code == 200
    assert pendiente.json()['informe']['marca'] == 'pendiente'
    assert pendiente.json()['informe']['correccion'] == 'Falta la superficie trabajada.'
    assert pendiente.json()['estado'] == 'formalizada'
    aprobado = marcar(cliente, 1, 'aprobado', 'Este texto no se guarda.')
    assert aprobado.json()['informe']['marca'] == 'aprobado'
    assert aprobado.json()['informe']['correccion'] == ''
    otro = b'%PDF-1.4\nsegundo\n%%EOF'
    pendiente = marcar(cliente, 1, 'pendiente', 'Vuelve a subir el informe.')
    reemplazo = entregar(cliente, 1, 'fo_pb_509_a', '2', contenido=otro)
    assert reemplazo.json()['informe']['marca'] == ''
    assert reemplazo.json()['informe']['correccion'] == ''
    archivo_id = reemplazo.json()['informe']['archivos'][0]['documento_id']
    descarga = cliente.get(f'/interno/v1/solicitudes/1/archivos/{archivo_id}', headers=cabecera('solicitante', '2', 'solicitante'))
    assert b'segundo' in descarga.content
    assert entregar(cliente, 2, 'facturas', '3').status_code == 200
    assert marcar(cliente, 2, 'aprobado').status_code == 422
    assert entregar(cliente, 2, 'listas_raya', '3').status_code == 200
    assert entregar(cliente, 2, 'fotografias', '3').status_code == 200
    psa = marcar(cliente, 2, 'pendiente', 'Faltan las fotografías del predio.')
    assert psa.status_code == 200
    assert psa.json()['informe']['correccion'] == 'Faltan las fotografías del predio.'
    assert [pieza['titulo'] for pieza in psa.json()['informe']['archivos']] == ['Facturas', 'Listas de raya', 'Fotografías del avance']
    plantacion = entregar(cliente, 3, 'informe', '1')
    assert plantacion.status_code == 200
    assert [pieza['clave'] for pieza in plantacion.json()['informe']['archivos']] == ['informe']
    vista = cliente.get('/interno/v1/solicitudes/1', headers=cabecera('seguimiento', '8'))
    assert vista.json()['informe']['archivos'][0]['titulo'] == 'FO-PB-509-A'
    assert vista.json()['informe']['correccion'] == ''
