from datetime import datetime
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy import inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infraestructura.configuracion import settings
from app.infraestructura.base_datos import Base, sesion
from app.main import app
from app.infraestructura.modelos import Solicitud
from app.general.superficie_solicitud import resumen_superficie, superficie_declarada


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        db.add(Solicitud(id=1, cuenta_id=1, convocatoria_id=1, programa='CC', nombre_solicitante='Prueba', delegacion='Toluca', estado='recibida', datos_tecnicos={'superficie_total': '10'}, superficie_ha=12, wkt='POLYGON((0 0, 1 0, 1 1, 0 0))'))
        db.commit()
    def db_prueba():
        with Session() as db:
            yield db
    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    with TestClient(app) as client:
        yield client, Session
    app.dependency_overrides.clear()
    engine.dispose()


def cabeceras(puesto='delegacion', delegacion='Toluca', clase='personal', usuario='7'):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': usuario, 'X-Clase': clase, 'X-Puesto': puesto, 'X-Delegacion': delegacion}


@pytest.mark.parametrize(('programa', 'datos', 'clave', 'valor'), [
    ('CC', {'superficie_total': '10'}, 'superficie_total', '10'),
    ('RHF', {'superficie_total': '11'}, 'superficie_total', '11'),
    ('PSA', {'superficie_estatal': '12', 'superficie_conafor': '3'}, 'superficie_estatal', '12'),
    ('PS', {'superficie_total': '13'}, 'superficie_total', '13'),
    ('PS', {'superficie_navidad': '2'}, 'superficie_navidad', '2'),
    ('PS', {'superficie_navidad': '2', 'superficie_total': '13'}, None, None),
    ('MFS', {'superficie_total': '7'}, None, None),
])
def test_programas(programa, datos, clave, valor):
    fila = Solicitud(programa=programa, datos_tecnicos=datos)
    campo, numero = superficie_declarada(fila)
    assert campo == clave and (str(numero) if numero is not None else None) == valor


@pytest.mark.parametrize(('comprobada', 'diferencia', 'porcentaje', 'resultado'), [('10.00', '0.00', '0.00', 'coincidente'), ('12', '2', '20.0', 'excedente'), ('8', '2', '20.0', 'deficit'), (None, None, None, 'pendiente')])
def test_calculo_y_persistencia(entorno, comprobada, diferencia, porcentaje, resultado):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    respuesta = client.put(ruta, headers=cabeceras(), json={'comprobada': comprobada, 'resultado': 'congruente', 'observaciones': 'Medición'})
    assert respuesta.status_code == 200, respuesta.text
    dato = respuesta.json()
    assert dato['diferencia'] == diferencia and dato['porcentaje'] == porcentaje
    assert dato['resultado'] == resultado
    if comprobada in ('8', '12'):
        assert dato['variacion'] == ('-2' if comprobada == '8' else '2')
        assert dato['variacion_porcentual'] == ('-20.0' if comprobada == '8' else '20.0')
    assert dato['responsable_id'] == 7 and datetime.fromisoformat(dato['fecha_validacion'])
    detalle = client.get('/interno/v1/solicitudes/1', headers=cabeceras())
    assert detalle.status_code == 200 and detalle.json()['validacion_superficie']['comprobada'] == comprobada
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.estado == 'recibida' and fila.superficie_ha == 12 and fila.datos_tecnicos == {'superficie_total': '10'}
        assert resumen_superficie(fila)['comprobada'] == comprobada


def test_carbono_rechaza_superficie_fuera_de_1_a_200(entorno):
    client, _session = entorno
    respuesta = client.put('/interno/v1/solicitudes/1/validacion-superficie', headers=cabeceras(), json={'comprobada': '0.5', 'observaciones': 'Por debajo del mínimo'})
    assert respuesta.status_code == 422
    assert '1 a 200' in respuesta.json()['detail']


def test_reintegro_en_especie_no_entra_a_la_bolsa():
    from decimal import Decimal
    from app.infraestructura.modelos import Solicitud
    from app.general.reintegro import entra_a_bolsa
    from app.general.superficie_solicitud import limite_superficie
    assert entra_a_bolsa('RHF', '0.00') is False
    assert entra_a_bolsa('PS', '0') is False
    assert entra_a_bolsa('CC', '280000.00') is True
    assert entra_a_bolsa('PSA', '100.00') is True
    assert limite_superficie(Solicitud(programa='MFS'), Decimal('10')) is None
    assert limite_superficie(Solicitud(programa='CC'), Decimal('10')) is None
    assert '0.25' in limite_superficie(Solicitud(programa='RHF', superficie_ha=Decimal('1')), Decimal('0.10'))


def test_cero_ausente_y_no_congruencia(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.datos_tecnicos = {'superficie_total': '0'}; db.commit()
    r = client.put(ruta, headers=cabeceras(), json={'comprobada': '2', 'resultado': 'no_congruente', 'observaciones': 'Diferencia observada'})
    assert r.status_code == 200 and r.json()['diferencia'] == '2' and r.json()['porcentaje'] is None
    assert client.put(ruta, headers=cabeceras(), json={'comprobada': '2', 'resultado': 'no_congruente', 'observaciones': ' '}).status_code == 422
    assert client.put(ruta, headers=cabeceras(), json={'resultado': 'congruente'}).json()['resultado'] == 'pendiente'


def test_resultado_automatico_y_area_tecnica_consulta(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    respuesta = client.put(ruta, headers=cabeceras(), json={'comprobada': '12', 'resultado': 'congruente', 'observaciones': 'Diferencia'})
    assert respuesta.status_code == 200 and respuesta.json()['resultado'] == 'excedente'
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = 'dictaminada_juridico'
        db.commit()
    detalle = client.get('/interno/v1/solicitudes/1', headers=cabeceras('area_tecnica'))
    assert detalle.status_code == 200 and detalle.json()['validacion_superficie']['comprobada'] == '12'


def test_registro_historico_y_datos_originales(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.validacion_superficie = {'declarada': None, 'campo_declarado': None, 'comprobada': '12', 'resultado': 'congruente', 'observaciones': 'Nota anterior'}
        db.commit()
    dato = client.get('/interno/v1/solicitudes/1', headers=cabeceras()).json()['validacion_superficie']
    assert (dato['declarada'], dato['resultado'], dato['observaciones']) == ('10', 'excedente', 'Nota anterior')
    respuesta = client.put('/interno/v1/solicitudes/1/validacion-superficie', headers=cabeceras(), json={'comprobada': '12', 'observaciones': 'Nota anterior'})
    assert respuesta.status_code == 200
    with Session() as db:
        assert db.get(Solicitud, 1).validacion_superficie['declarada'] is None


def test_calculo_previo_decimal_sin_persistir(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.datos_tecnicos = {'superficie_total': '0.3'}; db.commit()
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    preview = client.post(ruta + '/calcular', headers=cabeceras(), json={'comprobada': '0.300'}).json()
    assert preview['resultado'] == 'coincidente' and preview['diferencia'] == '0.000'
    assert client.post(ruta + '/calcular', headers=cabeceras('area_tecnica'), json={'comprobada': '0.3'}).status_code == 403
    with Session() as db:
        assert db.get(Solicitud, 1).validacion_superficie is None


def test_no_comparable_y_observaciones_obligatorias(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    assert client.put(ruta, headers=cabeceras(), json={'comprobada': '9'}).status_code == 422
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.programa = 'MFS'; db.commit()
    dato = client.put(ruta, headers=cabeceras(), json={'comprobada': '9'}).json()
    assert dato['resultado'] == 'no_comparable' and dato['diferencia'] is None


def test_historial_y_evidencia(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    assert client.put(ruta, headers=cabeceras(), json={'comprobada': '8', 'observaciones': 'Primera visita'}).status_code == 200
    assert client.put(ruta, headers=cabeceras(), json={'comprobada': '9', 'observaciones': 'Nueva medición'}).status_code == 200
    respuesta = client.post(ruta + '/evidencia', headers=cabeceras(), files={'archivo': ('visita.pdf', b'%PDF-1.4 evidencia', 'application/pdf')})
    assert respuesta.status_code == 200
    evidencia = next(x for x in respuesta.json()['archivos'] if x['clase'] == 'evidencia_visita')
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.validacion_superficie['historial'][0]['comprobada'] == '8'
        assert fila.validacion_superficie['historial'][0]['observaciones'] == 'Primera visita'
        assert fila.validacion_superficie['geografica_inicial'] == '12.0'
        fila.estado = 'dictaminada_juridico'; fila.dictamen_juridico = 'procedente'; db.commit()
    assert client.get(f"/interno/v1/solicitudes/1/archivos/{evidencia['id']}", headers=cabeceras('area_tecnica')).status_code == 200
    assert client.post(ruta + '/evidencia', headers=cabeceras('area_tecnica'), files={'archivo': ('x.pdf', b'pdf', 'application/pdf')}).status_code == 403


def test_dictamen_superficie_y_comite(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    assert client.put(ruta, headers=cabeceras(), json={'comprobada': '8', 'observaciones': 'Visita'}).status_code == 200
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.estado = 'dictaminada_juridico'; fila.dictamen_juridico = 'procedente'; db.commit()
    def dictamen(superficie, justificacion='', fundamentacion='Fundamento técnico del programa'):
        return client.post('/interno/v1/solicitudes/1/dictamen-tecnico', headers=cabeceras('area_tecnica'),
            data={'marca': 'factible', 'superficie_factible': superficie, 'justificacion_superficie': justificacion, 'fundamentacion': fundamentacion},
            files={'archivo': ('dictamen.pdf', b'%PDF-1.4 prueba', 'application/pdf')})
    assert dictamen('11').status_code == 422
    assert dictamen('9').status_code == 422
    assert dictamen('7').status_code == 422
    respuesta = dictamen('7', 'Zona excluida')
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()['estado'] == 'dictaminada_tecnico'
    detalle = client.get('/interno/v1/comite/solicitudes/1', headers=cabeceras('comite'))
    assert detalle.status_code == 200
    assert detalle.json()['dictamen_superficie']['superficie_factible'] == '7'
    assert detalle.json()['dictamen_superficie']['fundamentacion'] == 'Fundamento técnico del programa'


@pytest.mark.parametrize('valor', ['-1', 'NaN', 'Infinity', '-Infinity', 'texto', True, '1e9999', '1e-9999'])
def test_invalidos(entorno, valor):
    client, _ = entorno
    assert client.put('/interno/v1/solicitudes/1/validacion-superficie', headers=cabeceras(), json={'comprobada': valor}).status_code == 422


def test_permisos(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/validacion-superficie'
    assert client.put(ruta, json={}).status_code == 401
    assert client.put(ruta, headers=cabeceras('area_tecnica'), json={}).status_code == 403
    assert client.put(ruta, headers=cabeceras(usuario='0'), json={}).status_code == 403
    assert client.put(ruta, headers=cabeceras(delegacion='Texcoco'), json={}).status_code == 404
    assert client.put(ruta, headers=cabeceras(clase='solicitante'), json={}).status_code == 403
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.estado = 'enviada'; db.commit()
    assert client.put(ruta, headers=cabeceras(), json={}).status_code == 403


def test_migracion_independiente():
    archivo = Path(__file__).parents[1] / 'alembic/versions/20261209_0024_validacion_superficie.py'
    spec = importlib.util.spec_from_file_location('migracion_superficie', archivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert modulo.down_revision == '20261208_0023'
    engine = create_engine('sqlite://')
    with engine.begin() as conexion:
        conexion.exec_driver_sql('CREATE TABLE solicitud (id INTEGER PRIMARY KEY)')
        modulo.op = Operations(MigrationContext.configure(conexion))
        modulo.upgrade()
        assert 'validacion_superficie' in {c['name'] for c in inspect(conexion).get_columns('solicitud')}
        modulo.downgrade()
        assert 'validacion_superficie' not in {c['name'] for c in inspect(conexion).get_columns('solicitud')}
    engine.dispose()
