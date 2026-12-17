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
from app.infraestructura.modelos import Solicitud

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


def test_la_visita_la_guarda_la_delegacion_y_seguimiento_no_sube_el_formato(entorno):
    cliente = entorno
    assert cliente.post(
        '/interno/v1/seguimiento/solicitudes/1/verificacion',
        headers=cabecera('seguimiento', '8'),
        data={'clave': 'fo_pb_510'},
        files=[('archivo', ('verificacion.pdf', BytesIO(PDF), 'application/pdf'))],
    ).status_code == 404
    assert formalizar(cliente, 1).status_code == 201
    assert formalizar(cliente, 2).status_code == 201
    delegacion = {**cabecera('delegacion', '5'), 'X-Delegacion': 'Toluca'}
    primera = cliente.post(
        '/interno/v1/delegacion/seguimiento/1/visitas',
        headers=delegacion,
        data={'fecha': '2026-08-14'},
        files=[('archivo', ('minuta.pdf', BytesIO(PDF), 'application/pdf'))],
    )
    assert primera.status_code == 201
    assert len(primera.json()['periodo']['visitas']) == 1
    assert primera.json()['periodo']['visitas'][0]['cierre'] is False
    otro = b'%PDF-1.4\nsegundo\n%%EOF'
    segunda = cliente.post(
        '/interno/v1/delegacion/seguimiento/1/visitas',
        headers=delegacion,
        data={'fecha': '2026-10-03'},
        files=[('archivo', ('minuta.pdf', BytesIO(otro), 'application/pdf'))],
    )
    assert len(segunda.json()['periodo']['visitas']) == 2
    archivo_id = segunda.json()['periodo']['visitas'][1]['documento_id']
    descarga = cliente.get(f'/interno/v1/solicitudes/1/archivos/{archivo_id}', headers=cabecera('seguimiento', '8'))
    assert descarga.status_code == 200
    assert b'segundo' in descarga.content
    assert cliente.post(
        '/interno/v1/delegacion/seguimiento/1/archivo',
        headers=delegacion,
        data={'clave': 'formato'},
        files=[('archivo', ('formato.pdf', BytesIO(PDF), 'application/pdf'))],
    ).status_code == 422


def test_medicion_periodica_se_valida_antes_de_guardar_la_minuta(entorno, tmp_path):
    assert formalizar(entorno, 1).status_code == 201
    delegacion = {**cabecera("delegacion", "5"), "X-Delegacion": "Toluca"}

    def enviar(medicion):
        return entorno.post(
            "/interno/v1/delegacion/seguimiento/1/visitas",
            headers=delegacion,
            data={"fecha": "2026-08-14", "medicion": medicion},
            files={"archivo": ("minuta.pdf", BytesIO(PDF), "application/pdf")},
        )

    antes = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert enviar('{"lluvia": 5}').status_code == 422
    assert enviar('{"numero_poligonos": 1.1}').status_code == 422
    assert antes == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    creada = enviar('{"numero_poligonos": 2, "inventario": [{"especie":"Pino","plantas":18}]}')
    assert creada.status_code == 201, creada.text
    visitas = creada.json()["periodo"]["visitas"]
    assert len(visitas) == 1 and not visitas[0]["cierre"]
    assert visitas[0]["medicion"] == {"numero_poligonos": "2", "inventario": [{"especie": "Pino", "plantas": "18"}]}
