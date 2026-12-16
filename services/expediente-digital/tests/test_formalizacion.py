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
            Solicitud(cuenta_id=1, convocatoria_id=1, programa='CC', nombre_solicitante='Titular', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=2, convocatoria_id=1, programa='CC', nombre_solicitante='Titular 2', delegacion='Toluca', estado='dictaminada_juridico', dictamen_juridico='no_procedente', dictamen_tecnico=''),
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


def comite():
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': '7', 'X-Clase': 'personal', 'X-Puesto': 'comite'}


def resolver(cliente, identificador, resultado='aprobada'):
    return cliente.post(
        f'/interno/v1/comite/solicitudes/{identificador}/resolucion',
        headers=comite(),
        data={'resultado': resultado, 'numero_sesion': 'S-1', 'acuerdo': 'A-1', 'fecha_resolucion': date.today().isoformat(), 'motivo': 'Fundamento', 'observaciones': ''},
        files={'archivo': ('acuerdo.pdf', BytesIO(PDF), 'application/pdf')},
    )


def tecnica():
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': '5', 'X-Clase': 'personal', 'X-Puesto': 'area_tecnica'}


def finanzas(puesto='administracion_finanzas', usuario='4'):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': usuario, 'X-Clase': 'personal', 'X-Puesto': puesto}


def guardar(cliente: TestClient, identificador=1, formalizado='no', textos=('Conservar la plantación.', 'Reponer la planta.'), contenido=PDF, clabe='012345678901234567', metas=PDF, extras=()):
    archivos = [('compromisos', (None, texto)) for texto in textos]
    if contenido is not None:
        archivos.append(('archivo', ('contrato.pdf', BytesIO(contenido), 'application/pdf')))
    if metas is not None:
        archivos.append(('metas', ('metas.pdf', BytesIO(metas), 'application/pdf')))
    archivos.extend(extras)
    return cliente.post(
        f'/interno/v1/finanzas/solicitudes/{identificador}/contrato',
        headers=finanzas(),
        data={'formalizado': formalizado, 'clabe': clabe},
        files=archivos,
    )


def test_solo_beneficiaria_y_renglones(entorno):
    cliente, Session = entorno
    assert cliente.get('/interno/v1/finanzas/solicitudes').status_code == 401
    assert cliente.get('/interno/v1/finanzas/solicitudes', headers=finanzas('seguimiento')).status_code == 403
    with Session() as db:
        fila = db.get(Solicitud, 2)
        fila.estado = 'dictaminada_tecnico'
        fila.dictamen_juridico = 'procedente'
        fila.dictamen_tecnico = 'factible'
        db.commit()
    assert resolver(cliente, 2, 'lista_espera').status_code == 201
    rechazada = guardar(cliente, 2)
    assert rechazada.status_code == 404, rechazada.text
    assert resolver(cliente, 1).status_code == 201
    assert guardar(cliente, contenido=b'no es pdf').status_code == 422
    borrador = guardar(cliente)
    assert borrador.status_code == 201
    assert borrador.json()['estado'] == 'resuelta'
    assert borrador.json()['contrato']['formalizado'] is False
    assert [item['texto'] for item in borrador.json()['contrato']['compromisos']] == ['Conservar la plantación.', 'Reponer la planta.']
    assert borrador.json()['contrato']['clabe'] == '012345678901234567'
    assert borrador.json()['anexos'][0]['titulo'].startswith('FO-PB-520-B')
    assert guardar(cliente, clabe='123').status_code == 422
    propio = cliente.get('/interno/v1/solicitudes', headers={'X-Interno': settings.interno_token, 'X-Usuario-Id': '1', 'X-Clase': 'solicitante'})
    assert propio.status_code == 200
    assert propio.json()[0]['contrato']['documento_id']
    cerrado = guardar(cliente, formalizado='si')
    assert cerrado.status_code == 201
    assert cerrado.json()['estado'] == 'formalizada'
    assert guardar(cliente, formalizado='si').status_code == 409
    compromiso = cerrado.json()['contrato']['compromisos'][0]['id']
    otro = cerrado.json()['contrato']['compromisos'][1]['id']
    avance = cliente.post(f'/interno/v1/seguimiento/compromisos/{compromiso}', headers=finanzas('seguimiento', '8'), data={'marcado': 'si'})
    assert avance.status_code == 200
    marcado = next(item for item in avance.json()['contrato']['compromisos'] if item['id'] == compromiso)
    assert marcado['marcado'] is True and marcado['documento_id'] is None
    con_archivo = cliente.post(
        f'/interno/v1/seguimiento/compromisos/{otro}',
        headers=finanzas('seguimiento', '8'),
        data={'marcado': 'no'},
        files={'archivo': ('minuta.pdf', BytesIO(PDF), 'application/pdf')},
    )
    assert con_archivo.status_code == 422
    assert cliente.post(f'/interno/v1/seguimiento/compromisos/{compromiso}', headers=finanzas(), data={'marcado': 'si'}).status_code == 403
    assert cliente.get('/interno/v1/seguimiento/solicitudes', headers=comite()).status_code == 403


def test_clabe_metas_y_navidad(entorno):
    cliente, Session = entorno
    with Session() as db:
        db.add_all([
            Solicitud(cuenta_id=3, convocatoria_id=1, programa='CC', nombre_solicitante='Sin metas', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=4, convocatoria_id=1, programa='PSA', nombre_solicitante='Elena', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=5, convocatoria_id=1, programa='PS', nombre_solicitante='Navidad', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible', datos_tecnicos={'superficie_navidad': '2', 'anio_establecimiento': '2024'}),
            Solicitud(cuenta_id=6, convocatoria_id=1, programa='CC', tipo='nucleo_agrario', nombre_solicitante='Ejido', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
        ])
        db.commit()
    for identificador in (3, 4, 5, 6):
        assert resolver(cliente, identificador).status_code == 201
    assert guardar(cliente, 3, formalizado='si', metas=None).status_code == 422
    psa = guardar(cliente, 4, formalizado='si', clabe='')
    assert psa.status_code == 201
    assert psa.json()['contrato']['clabe'] == ''
    assert psa.json()['pide_clabe'] is False
    assert psa.json()['anexos'][0]['titulo'] == 'FO-PB-520 A'
    navidad = guardar(cliente, 5, formalizado='si', clabe='')
    assert navidad.status_code == 201
    assert navidad.json()['pide_clabe'] is False
    assert navidad.json()['anexos'][0]['titulo'] == 'Compromisos'
    bandeja = cliente.get('/interno/v1/finanzas/entregas', headers=finanzas())
    assert bandeja.status_code == 200
    assert all(fila['id'] != 5 for fila in bandeja.json())
    assert guardar(cliente, 6, formalizado='si').status_code == 422
    nucleo = guardar(
        cliente, 6, formalizado='si',
        extras=[
            ('cuenta', ('cuenta.pdf', BytesIO(PDF), 'application/pdf')),
            ('anexo', ('anexo.pdf', BytesIO(PDF), 'application/pdf')),
        ],
    )
    assert nucleo.status_code == 201
    titulos = [pieza['titulo'] for pieza in nucleo.json()['anexos']]
    assert 'Cuenta mancomunada' in titulos and 'Anexo técnico' in titulos


def test_adhesion_solo_beneficiaria(entorno):
    cliente, Session = entorno
    assert cliente.get('/interno/v1/tecnica/adhesion').status_code == 401
    assert cliente.get('/interno/v1/tecnica/adhesion', headers=finanzas()).status_code == 403
    assert resolver(cliente, 1).status_code == 201
    with Session() as db:
        fila = db.get(Solicitud, 2)
        fila.estado = 'dictaminada_tecnico'
        fila.dictamen_juridico = 'procedente'
        fila.dictamen_tecnico = 'factible'
        db.add(Solicitud(
            cuenta_id=9, convocatoria_id=1, programa='RHF', nombre_solicitante='Pedro', nombre_predio='Los Pinos',
            delegacion='Tejupilco', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible',
            superficie_ha=10, validacion_superficie={'dictamen_superficie': {'superficie_asignada': '4'}},
        ))
        db.commit()
        restauracion = db.query(Solicitud).filter_by(nombre_solicitante='Pedro').one().id
    assert resolver(cliente, 2, 'lista_espera').status_code == 201
    lista = cliente.get('/interno/v1/tecnica/adhesion', headers=tecnica())
    assert lista.status_code == 200
    assert [fila['id'] for fila in lista.json()['filas']] == [1]
    assert lista.json()['fuera']['espera'] == 1
    assert cliente.get('/interno/v1/tecnica/adhesion/2', headers=tecnica()).status_code == 404
    incompleto = cliente.post(
        '/interno/v1/tecnica/adhesion/1',
        headers=tecnica(),
        data={'instrumento': 'adhesion'},
        files=[('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf'))],
    )
    assert incompleto.status_code == 422
    assert 'FO-PB-520-B' in incompleto.json()['detail']
    guardado = cliente.post(
        '/interno/v1/tecnica/adhesion/1',
        headers=tecnica(),
        data={'banco': 'Banco del Bienestar', 'cuenta': '0123456789', 'clabe': '012345678901234567'},
        files=[
            ('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf')),
            ('metas', ('actividades.pdf', BytesIO(PDF), 'application/pdf')),
            ('documento_bancario', ('banco.pdf', BytesIO(PDF), 'application/pdf')),
        ],
    )
    assert guardado.status_code == 201, guardado.text
    assert guardado.json()['adhesion'] == 'en_expediente'
    repetido = cliente.post(
        '/interno/v1/tecnica/adhesion/1',
        headers=tecnica(),
        data={'banco': 'Banco del Bienestar', 'cuenta': '0123456789', 'clabe': '012345678901234567'},
        files=[
            ('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf')),
            ('metas', ('actividades.pdf', BytesIO(PDF), 'application/pdf')),
            ('documento_bancario', ('banco.pdf', BytesIO(PDF), 'application/pdf')),
        ],
    )
    assert repetido.status_code == 409
    assert 'expediente' in repetido.json()['detail']
    assert guardado.json()['clabe'] == '012345678901234567'
    assert guardado.json()['piezas'][1]['documento_id']
    pagos = cliente.get('/interno/v1/finanzas/pagos', headers=finanzas())
    assert pagos.status_code == 200
    assert pagos.json()[0]['cuenta'] == '0123456789'
    despues = cliente.get('/interno/v1/tecnica/adhesion', headers=tecnica())
    assert all(fila['id'] != 1 for fila in despues.json()['filas'])
    assert resolver(cliente, restauracion).status_code == 201
    bloqueo = cliente.post(
        f'/interno/v1/tecnica/adhesion/{restauracion}',
        headers=tecnica(),
        files=[('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf'))],
    )
    assert bloqueo.status_code == 422
    assert 'PTRFI' in bloqueo.json()['detail']
