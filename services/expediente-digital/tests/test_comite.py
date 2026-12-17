from datetime import date
from io import BytesIO
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.orm import Session as SASession, sessionmaker
from sqlalchemy.pool import StaticPool

from app.infraestructura.clientes.dictaminacion import resultados_permitidos
from app.infraestructura.configuracion import settings
from app.infraestructura.base_datos import Base, sesion
from app.main import app
from app.infraestructura.modelos import Solicitud


@pytest.mark.parametrize(('juridico', 'tecnico', 'esperados'), [
    ('', '', set()), ('no_procedente', '', {'no_aprobada'}),
    ('procedente', '', set()), ('procedente', 'no_factible', {'no_aprobada'}),
    ('procedente', 'factible', {'aprobada', 'lista_espera', 'no_aprobada'}),
    ('desconocido', 'factible', set()),
])
def test_reglas(juridico, tecnico, esperados):
    assert resultados_permitidos(juridico, tecnico) == esperados


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    @event.listens_for(engine, 'connect')
    def foreign_keys(conexion, _):
        conexion.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        db.add_all([Solicitud(cuenta_id=1, convocatoria_id=1, programa='CC', nombre_solicitante='Titular', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
                    Solicitud(cuenta_id=2, convocatoria_id=1, programa='CC', nombre_solicitante='Titular 2', delegacion='Toluca', estado='dictaminada_juridico', dictamen_juridico='no_procedente', dictamen_tecnico=''),
                    Solicitud(cuenta_id=3, convocatoria_id=1, programa='CC', nombre_solicitante='Titular 3', delegacion='Toluca', estado='recibida', dictamen_juridico='', dictamen_tecnico='')])
        db.commit()
    def db_prueba():
        with Session() as db:
            yield db
    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    yield TestClient(app), Session, tmp_path
    app.dependency_overrides.clear()
    engine.dispose()


def headers(puesto='comite', clase='personal'):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': '7', 'X-Clase': clase, 'X-Puesto': puesto}


def enviar(cliente, identificador, resultado='aprobada', contenido=b'%PDF-1.4\n%%EOF'):
    return cliente.post(f'/interno/v1/comite/solicitudes/{identificador}/resolucion', headers=headers(),
                       data={'resultado': resultado, 'numero_sesion': 'S-1', 'acuerdo': 'A-1', 'fecha_resolucion': date.today().isoformat(), 'motivo': 'Fundamento', 'observaciones': ''},
                       files={'archivo': ('acuerdo.pdf', BytesIO(contenido), 'application/pdf')})


def test_acceso_y_consulta(entorno):
    cliente, _, _ = entorno
    assert cliente.get('/interno/v1/comite/solicitudes').status_code == 401
    assert cliente.get('/interno/v1/comite/solicitudes', headers=headers('area_tecnica')).status_code == 403
    assert cliente.get('/interno/v1/comite/solicitudes/1', headers=headers('area_tecnica')).status_code == 403
    respuesta = cliente.post('/interno/v1/comite/solicitudes/1/resolucion', headers=headers('area_tecnica'),
                             data={'resultado': 'aprobada', 'numero_sesion': 'S', 'acuerdo': 'A', 'fecha_resolucion': '2026-12-03', 'motivo': 'F'},
                             files={'archivo': ('a.pdf', b'%PDF-1.4', 'application/pdf')})
    assert respuesta.status_code == 403
    respuesta = cliente.get('/interno/v1/comite/solicitudes/1', headers=headers())
    assert respuesta.status_code == 200
    assert respuesta.json()['nombre_solicitante'] == 'Titular'


@pytest.mark.parametrize('resultado', ['aprobada', 'lista_espera', 'no_aprobada'])
def test_persistencia_evidencia_y_duplicado(entorno, resultado):
    cliente, Session, carpeta = entorno
    respuesta = enviar(cliente, 1, resultado)
    assert respuesta.status_code == 201, respuesta.text
    guardada = respuesta.json()
    assert guardada['resultado'] == resultado and guardada['usuario_id'] == 7
    with Session() as db:
        assert db.get(Solicitud, 1).estado == 'resuelta'
    assert cliente.get('/interno/v1/comite/solicitudes/1', headers=headers()).json()['resolucion']['resultado'] == resultado
    bandeja = cliente.get('/interno/v1/comite/solicitudes', headers=headers()).json()
    assert next(item['resolucion']['resultado'] for item in bandeja if item['id'] == 1) == resultado
    assert all(item['id'] != 3 for item in bandeja)
    archivo = cliente.get(f"/interno/v1/solicitudes/1/archivos/{guardada['documento_id']}", headers=headers())
    assert archivo.status_code == 200 and archivo.content.startswith(b'%PDF-')
    assert cliente.get(f"/interno/v1/solicitudes/1/archivos/{guardada['documento_id']}", headers=headers('area_tecnica')).status_code == 404
    assert len(list(carpeta.rglob('*.pdf'))) == 1
    propio = {'X-Interno': settings.interno_token, 'X-Usuario-Id': '1', 'X-Clase': 'solicitante', 'X-Puesto': 'solicitante'}
    assert cliente.get(f"/interno/v1/solicitudes/1/archivos/{guardada['documento_id']}", headers=propio).status_code == 200
    propia = cliente.get('/interno/v1/solicitudes', headers=propio)
    assert propia.status_code == 200
    assert propia.json()[0]['estado'] == 'resuelta'
    assert propia.json()[0]['resolucion']['resultado'] == resultado
    assert enviar(cliente, 1, resultado).status_code == 409


def test_bloqueos_y_pdf(entorno):
    cliente, Session, carpeta = entorno
    assert enviar(cliente, 3, 'no_aprobada').status_code == 409
    assert enviar(cliente, 2, 'aprobada').status_code == 409
    assert enviar(cliente, 1, contenido=b'no es pdf').status_code == 422
    assert not list(carpeta.rglob('*.pdf'))
    assert enviar(cliente, 2, 'no_aprobada').status_code == 201
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.dictamen_tecnico = ''
        db.commit()
    assert enviar(cliente, 1, 'no_aprobada').status_code == 409
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.dictamen_tecnico = 'no_factible'
        db.commit()
    assert enviar(cliente, 1, 'lista_espera').status_code == 409
    assert enviar(cliente, 1, 'no_aprobada').status_code == 201


def test_lista_se_descarga_aunque_falten_resoluciones(entorno):
    cliente, _, _ = entorno
    vacia = cliente.get('/interno/v1/comite/convocatorias/1/lista', headers=headers())
    assert vacia.status_code == 200 and vacia.content.startswith(b'%PDF-')
    assert enviar(cliente, 1, 'aprobada').status_code == 201
    pdf = cliente.get('/interno/v1/comite/convocatorias/1/lista', headers=headers())
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF-')
    assert 'La firma del contrato es en persona'.encode('latin-1') in pdf.content
    assert cliente.get('/interno/v1/comite/convocatorias/1/lista', headers=headers('area_tecnica')).status_code == 403


def test_migracion_aditiva_y_reversible():
    ruta = Path(__file__).parents[1] / 'alembic/versions/20261203_0014_resolucion_comite.py'
    spec = importlib.util.spec_from_file_location('migracion_comite', ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    engine = create_engine('sqlite://')
    with engine.begin() as conexion:
        conexion.exec_driver_sql('CREATE TABLE solicitud (id INTEGER PRIMARY KEY)')
        conexion.exec_driver_sql('CREATE TABLE documento_solicitud (id INTEGER PRIMARY KEY)')
        contexto = MigrationContext.configure(conexion)
        with Operations.context(contexto):
            modulo.upgrade()
            assert 'resolucion_comite' in inspect(conexion).get_table_names()
            modulo.downgrade()
            assert 'resolucion_comite' not in inspect(conexion).get_table_names()
            assert 'solicitud' in inspect(conexion).get_table_names()
    engine.dispose()


def test_acuse_de_sesion_aprobada(entorno):
    from fastapi import HTTPException
    from app.aplicacion.comite import pdf_acuse
    from app.contratos.comite import AcuseEntrada
    from app.infraestructura.clientes import dictaminacion
    cliente, _, carpeta = entorno
    asientos = [
        {'id': 'presidencia', 'presencia': 'estuvo', 'voto': 'aprueba'},
        {'id': 'secretaria', 'presencia': 'estuvo', 'voto': 'aprueba'},
        {'id': 'conafor', 'presencia': 'estuvo', 'voto': 'no_aprueba'},
        {'id': 'semarnat', 'presencia': 'estuvo', 'voto': 'abstencion'},
        {'id': 'chapingo', 'presencia': 'estuvo', 'voto': 'aprueba'},
        {'id': 'colegio', 'presencia': 'estuvo', 'voto': 'aprueba'},
        {'id': 'ampf', 'presencia': 'estuvo', 'voto': 'aprueba'},
        {'id': 'pmc', 'presencia': 'no_estuvo', 'voto': ''},
        {'id': 'ejidos', 'presencia': 'no_estuvo', 'voto': ''},
        {'id': 'contraloria', 'presencia': 'estuvo', 'voto': ''},
    ]
    cuerpo = AcuseEntrada(programa='CC', sesion='10', acuerdo='10', fecha='2026-12-14', asientos=asientos)
    assert cliente.post('/interno/v1/comite/acuse', headers=headers('area_tecnica'), json=cuerpo.model_dump()).status_code == 403
    assert cliente.post('/interno/v1/comite/acuse', headers=headers(), json=cuerpo.model_dump()).status_code == 410
    with pytest.raises(HTTPException) as falta:
        pdf_acuse(AcuseEntrada(programa='CC', sesion='10', acuerdo='10', fecha='2026-12-14', asientos=asientos[:4]))
    assert falta.value.status_code == 422
    evaluacion = dictaminacion.asistencia(cuerpo)
    datos = {'cuerpo': cuerpo.model_dump(), 'evaluacion': evaluacion.model_dump()}
    assert cliente.post('/interno/v1/comite/acuse/materializar', headers=headers(), json=datos).status_code == 403
    respuesta = cliente.post('/interno/v1/comite/acuse/materializar', headers=headers('orquestador', 'servicio'), json=datos)
    assert respuesta.status_code == 200
    assert respuesta.content.startswith(b'%PDF-')
    assert 'Presidencia: Estuvo. Aprueba.'.encode('latin-1') in respuesta.content
    assert 'CONAFOR: Estuvo. No aprueba.'.encode('latin-1') in respuesta.content
    assert 'SEMARNAT: Estuvo. Abstenci'.encode('latin-1') in respuesta.content
    assert (carpeta / 'comite' / 'acuse-sesion-cc.pdf').is_file()


def test_error_al_confirmar_limpia_evidencia_y_transaccion(entorno, monkeypatch):
    cliente, Session, carpeta = entorno
    def fallar_commit(_):
        raise RuntimeError('fallo de confirmación simulado')
    monkeypatch.setattr(SASession, 'commit', fallar_commit)
    with pytest.raises(RuntimeError, match='fallo de confirmación'):
        enviar(cliente, 1)
    assert not list(carpeta.rglob('*.pdf'))
    with Session() as db:
        from app.infraestructura.modelos import DocumentoSolicitud, ResolucionComite
        assert db.query(DocumentoSolicitud).count() == 0
        assert db.query(ResolucionComite).count() == 0


def test_la_resolucion_se_persiste_en_su_propietario_y_se_proyecta(entorno, proveedores):
    import sqlite3

    from app.infraestructura.modelos import ResolucionComite

    cliente, Session, _ = entorno
    respuesta = enviar(cliente, 1, 'aprobada')
    assert respuesta.status_code == 201, respuesta.text
    with Session() as db:
        proyeccion = db.get(ResolucionComite, respuesta.json()['id'])
        assert proyeccion.acto_id is not None and proyeccion.version_acto == 1
        acto_id = proyeccion.acto_id
    with sqlite3.connect(proveedores._base('dictaminacion')) as conexion:
        fila = conexion.execute(
            'SELECT id, solicitud_id, resultado, vigente, programa FROM resolucion_comite WHERE id=?',
            (acto_id,),
        ).fetchone()
    assert fila == (acto_id, 1, 'aprobada', 1, 'CC')


def test_el_reintento_con_operacion_no_duplica_la_resolucion(entorno):
    cliente, Session, carpeta = entorno
    cabeceras = {**headers(), 'X-Operacion-ID': 'res-op-1'}
    primero = cliente.post('/interno/v1/comite/solicitudes/1/resolucion', headers=cabeceras,
                           data={'resultado': 'aprobada', 'numero_sesion': 'S-1', 'acuerdo': 'A-1',
                                 'fecha_resolucion': '2026-12-03', 'motivo': 'Fundamento', 'observaciones': ''},
                           files={'archivo': ('acuerdo.pdf', BytesIO(b'%PDF-1.4\n%%EOF'), 'application/pdf')})
    assert primero.status_code == 201, primero.text
    segundo = cliente.post('/interno/v1/comite/solicitudes/1/resolucion', headers=cabeceras,
                           data={'resultado': 'aprobada', 'numero_sesion': 'S-1', 'acuerdo': 'A-1',
                                 'fecha_resolucion': '2026-12-03', 'motivo': 'Fundamento', 'observaciones': ''},
                           files={'archivo': ('acuerdo.pdf', BytesIO(b'%PDF-1.4\n%%EOF'), 'application/pdf')})
    assert segundo.status_code == 201 and segundo.json()['id'] == primero.json()['id']
    assert len(list(carpeta.rglob('*.pdf'))) == 1


def test_exportacion_solo_lectura_del_historico(entorno):
    cliente, _, _ = entorno
    resuelta = enviar(cliente, 1, 'aprobada')
    assert resuelta.status_code == 201
    servicio = {'X-Interno': settings.interno_token, 'X-Usuario-Id': '0', 'X-Clase': 'servicio',
                'X-Puesto': 'orquestador'}
    assert cliente.get('/interno/v1/comite/resoluciones/exportar', headers=headers()).status_code == 403
    respuesta = cliente.get('/interno/v1/comite/resoluciones/exportar', headers=servicio)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo['total'] == 1
    registro = cuerpo['registros'][0]
    assert registro['solicitud_id'] == 1 and registro['resultado'] == 'aprobada'
    assert registro['documento']['id'] == resuelta.json()['documento_id']
    assert 'huella' not in registro
