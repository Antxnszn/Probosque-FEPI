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
        db.add_all([
            Solicitud(cuenta_id=1, convocatoria_id=1, programa='PS', nombre_solicitante='Carmen Ruiz', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=2, convocatoria_id=1, programa='PSA', nombre_solicitante='Elena Cruz', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
        ])
        db.commit()

    def db_prueba():
        with Session() as db:
            yield db

    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    yield TestClient(app), Session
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
            ('compromisos', (None, 'Conservar la plantación.')),
            ('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf')),
            ('metas', ('metas.pdf', BytesIO(PDF), 'application/pdf')),
        ],
    )


def avisar(cliente, ruta, puesto, usuario, monto='96000', contenido=PDF):
    archivos = [('archivo', ('comprobante.pdf', BytesIO(contenido), 'application/pdf'))] if contenido is not None else []
    return cliente.post(
        ruta,
        headers=cabecera(puesto, usuario),
        data={'fecha': '2026-06-15', 'tipo': 'Primera entrega', 'monto': monto},
        files=archivos,
    )


def test_el_aviso_lo_deja_quien_hizo_la_entrega(entorno):
    cliente, _sesion = entorno
    assert formalizar(cliente, 1).status_code == 201
    assert formalizar(cliente, 2).status_code == 201
    finanzas = cliente.get('/interno/v1/finanzas/entregas', headers=cabecera('administracion_finanzas', '4'))
    fiduciaria = cliente.get('/interno/v1/fiduciaria/entregas', headers=cabecera('fiduciaria', '8'))
    assert [fila['id'] for fila in finanzas.json()] == [1]
    assert [fila['id'] for fila in fiduciaria.json()] == [2]
    assert avisar(cliente, '/interno/v1/finanzas/entregas/2', 'administracion_finanzas', '4').status_code == 404
    assert avisar(cliente, '/interno/v1/finanzas/entregas/1', 'administracion_finanzas', '4', contenido=b'no').status_code == 422
    aviso = avisar(cliente, '/interno/v1/finanzas/entregas/1', 'administracion_finanzas', '4')
    assert aviso.status_code == 201
    assert aviso.json()['estado'] == 'formalizada'
    assert aviso.json()['entregas'][0]['monto'] == '96000.00'
    assert aviso.json()['entregas'][0]['confirmada'] is False
    assert avisar(cliente, '/interno/v1/finanzas/entregas/1', 'administracion_finanzas', '4', monto='fgheel').status_code == 422
    cheque = avisar(cliente, '/interno/v1/fiduciaria/entregas/2', 'fiduciaria', '8', monto='$67,200.00')
    assert cheque.status_code == 201
    assert cheque.json()['entregas'][0]['monto'] == '67200.00'
    entrega_id = aviso.json()['entregas'][0]['id']
    assert cliente.post(f'/interno/v1/entregas/{entrega_id}/confirmar', headers=cabecera('administracion_finanzas', '4')).status_code == 403
    confirmada = cliente.post(f'/interno/v1/entregas/{entrega_id}/confirmar', headers=cabecera('solicitante', '1', 'solicitante'))
    assert confirmada.status_code == 200
    assert confirmada.json()['entregas'][0]['confirmada'] is True
    assert cliente.post(f'/interno/v1/entregas/{entrega_id}/confirmar', headers=cabecera('solicitante', '1', 'solicitante')).status_code == 409


def test_la_adhesion_entra_a_entregas(entorno):
    cliente, Session = entorno
    with Session() as db:
        fila = Solicitud(
            cuenta_id=3, convocatoria_id=1, programa='CC', nombre_solicitante='Rosa Méndez',
            nombre_predio='Loma de San Miguel', delegacion='Toluca', estado='resuelta',
            superficie_ha=7.0144, validacion_superficie={'dictamen_superficie': {'superficie_asignada': '7.0144'}},
        )
        db.add(fila)
        db.flush()
        acuerdo = DocumentoSolicitud(solicitud_id=fila.id, clase='acuerdo_comite', nombre='acuerdo.pdf', titulo='Acuerdo', ruta='acuerdo.pdf')
        contrato = DocumentoSolicitud(solicitud_id=fila.id, clase='contrato_adhesion', nombre='contrato.pdf', titulo='Contrato de adhesión', ruta='contrato.pdf')
        db.add_all([acuerdo, contrato])
        db.flush()
        db.add(ResolucionComite(
            solicitud_id=fila.id, documento_id=acuerdo.id, resultado='aprobada', sesion='S-1', acuerdo='A-1',
            fecha_resolucion=date(2026, 12, 4), motivo='Beneficiaria', usuario_id=7,
        ))
        db.commit()
        identificador = fila.id
    lista = cliente.get('/interno/v1/finanzas/entregas', headers=cabecera('administracion_finanzas', '4'))
    assert lista.status_code == 200
    encontrada = next(item for item in lista.json() if item['id'] == identificador)
    assert encontrada['pago']['monto'] == '14028.80'
    assert encontrada['pago']['porcentaje'] == 70
    assert encontrada['pago']['monto_inicial'] == '9820.16'
    assert encontrada['pago']['documento_id']
    detalle = cliente.get(f'/interno/v1/finanzas/entregas/{identificador}', headers=cabecera('administracion_finanzas', '4'))
    assert detalle.status_code == 200
    assert '70 %' in detalle.json()['pago']['texto']
