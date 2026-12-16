from datetime import date
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infraestructura.configuracion import settings
from app.infraestructura.base_datos import Base, sesion
from app.main import app
from app.infraestructura.modelos import DocumentoSolicitud, ResolucionComite, Solicitud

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
        db.add(Solicitud(
            cuenta_id=1, convocatoria_id=1, programa='CC', nombre_solicitante='Méndez Solís Rosa',
            nombre_predio='Loma de San Miguel', delegacion='Toluca', estado='resuelta', superficie_ha=7.0144,
            folio='CC-2026-0005', validacion_superficie={'dictamen_superficie': {'superficie_asignada': '7.0144'}},
        ))
        db.flush()
        contrato = DocumentoSolicitud(solicitud_id=1, clase='contrato_adhesion', nombre='contrato.pdf', titulo='Contrato de adhesión', ruta='contrato.pdf')
        acuerdo = DocumentoSolicitud(solicitud_id=1, clase='acuerdo_comite', nombre='acuerdo.pdf', titulo='Acuerdo', ruta='acuerdo.pdf')
        db.add_all([contrato, acuerdo])
        db.flush()
        db.add(ResolucionComite(
            solicitud_id=1, documento_id=acuerdo.id, vigente=True, resultado='aprobada', sesion='S-1', acuerdo='A-1',
            fecha_resolucion=date(2026, 12, 4), motivo='Fundamento', observaciones='', usuario_id=6,
        ))
        db.commit()

    def db_prueba():
        with Session() as db:
            yield db

    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    yield TestClient(app), Session
    app.dependency_overrides.clear()
    engine.dispose()


def cabecera(puesto, usuario, delegacion=''):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': usuario, 'X-Clase': 'personal', 'X-Puesto': puesto, 'X-Delegacion': delegacion}


def test_la_segunda_ministracion_espera_el_informe(entorno):
    cliente, Session = entorno
    lista = cliente.get('/interno/v1/delegacion/pedidos', headers=cabecera('delegacion', '3', 'Toluca'))
    assert lista.status_code == 200
    filas = {fila['orden']: fila for fila in lista.json()}
    assert filas[1]['pedido'] == 'sin_oficio'
    assert filas[1]['puede_abrir'] is True
    assert filas[1]['monto'] == '9820.16'
    assert filas[2]['pedido'] == 'espera_primero'
    assert filas[2]['puede_abrir'] is False

    oficio = cliente.post(
        '/interno/v1/delegacion/pedidos/1',
        headers=cabecera('delegacion', '3', 'Toluca'),
        data={'orden': '1', 'medio': 'transferencia', 'emisor': 'Delia Toluca'},
    )
    assert oficio.status_code == 201
    assert oficio.json()['pedido'] == 'oficio'
    pdf = cliente.get(f"/interno/v1/solicitudes/1/archivos/{oficio.json()['oficio_id']}", headers=cabecera('delegacion', '3', 'Toluca'))
    assert pdf.status_code == 200
    assert pdf.content.startswith(b'%PDF')

    turno = cliente.post(
        '/interno/v1/tecnica/pedidos/1/turnar',
        headers=cabecera('area_tecnica', '5'),
        data={'orden': '1'},
    )
    assert turno.status_code == 200
    assert turno.json()['pedido'] == 'turnado'
    assert cliente.get('/interno/v1/finanzas/pedidos', headers=cabecera('administracion_finanzas', '7')).json()[0]['pedido'] == 'turnado'

    aviso = cliente.post(
        '/interno/v1/finanzas/pedidos/1',
        headers=cabecera('administracion_finanzas', '7'),
        data={'orden': '1', 'fecha': '2026-12-14'},
        files={'archivo': ('transferencia.pdf', BytesIO(PDF), 'application/pdf')},
    )
    assert aviso.status_code == 200
    assert aviso.json()['pedido'] == 'avisado'
    assert aviso.json()['monto'] == '9820.16'

    segunda = {fila['orden']: fila for fila in cliente.get('/interno/v1/delegacion/pedidos', headers=cabecera('delegacion', '3', 'Toluca')).json()}[2]
    assert segunda['pedido'] == 'espera_informe'
    assert segunda['puede_abrir'] is False
    cerrado = cliente.post(
        '/interno/v1/delegacion/pedidos/1',
        headers=cabecera('delegacion', '3', 'Toluca'),
        data={'orden': '2', 'medio': 'transferencia', 'emisor': 'Delia Toluca'},
    )
    assert cerrado.status_code == 409

    with Session() as db:
        db.add(DocumentoSolicitud(solicitud_id=1, clase='informe_509', nombre='509.pdf', titulo='FO-PB-509-A', ruta='509.pdf'))
        fila = db.get(Solicitud, 1)
        fila.informe_marca = 'completo'
        db.commit()
    abierta = {fila['orden']: fila for fila in cliente.get('/interno/v1/delegacion/pedidos', headers=cabecera('delegacion', '3', 'Toluca')).json()}[2]
    assert abierta['pedido'] == 'sin_oficio'
    assert abierta['puede_abrir'] is True
    assert abierta['monto'] == '4208.64'
