import pytest

from app.modelos import Solicitud
from test_validacion_superficie import entorno, cabeceras

RUTA = '/interno/v1/solicitudes/1/informe-visita'


def cuerpo(**valores):
    return {'version': 0, 'estado': 'borrador', 'datos': {}, **valores}


@pytest.mark.parametrize(('programa', 'datos'), [
    ('CC', {'densidad': '0', 'edad': '12', 'compensacion_carbono': 'sin_determinar'}),
    ('PSA', {'cobertura_forestal': '100', 'cuerpo_agua': 'no', 'tala': 'no_aplica'}),
    ('RHF', {'cobertura_copa': '25', 'poligonos': ['0', '1.5']}),
    ('PS', {'numero_poligonos': '2', 'especies': 'Pino', 'area_natural': 'si'}),
    ('MFS', {'masa_arbolada': 'sin_determinar', 'sobreposicion': 'no'}),
])
def test_programas_y_recuperacion(entorno, programa, datos):
    client, Session = entorno
    with Session() as db:
        db.get(Solicitud, 1).programa = programa
        db.commit()
    r = client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos, tecnico='Técnico en campo'))
    assert r.status_code == 200, r.text
    assert r.json()['informe']['datos'] == datos
    r = client.get(RUTA, headers=cabeceras('area_tecnica'))
    assert r.status_code == 200 and r.json()['informe']['tecnico'] == 'Técnico en campo'
    assert r.json()['superficie']['geografica'] == '12.0'
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.estado == 'recibida' and fila.superficie_ha == 12 and fila.datos_tecnicos == {'superficie_total': '10'}


@pytest.mark.parametrize('datos', [{'densidad': '101'}, {'densidad': '-1'}, {'densidad': 'NaN'}, {'edad': 'Infinity'}, {'numero_poligonos': '1'}, {'tala': 'no'}])
def test_datos_invalidos(entorno, datos):
    client, _ = entorno
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos)).status_code == 422


def test_historial_concurrencia_privacidad_y_finalizacion(entorno):
    client, Session = entorno
    solicitante = cabeceras(puesto='', clase='solicitante', usuario='1')
    assert client.get(RUTA, headers=solicitante).status_code == 403
    assert client.put(RUTA, headers=cabeceras('area_tecnica'), json=cuerpo()).status_code == 403
    assert client.put(RUTA, headers=cabeceras(delegacion='Texcoco'), json=cuerpo()).status_code == 404
    r = client.put(RUTA, headers=cabeceras(), json=cuerpo(observaciones='Nota interna'))
    assert r.status_code == 200 and r.json()['informe']['capturista_id'] == 7
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo()).status_code == 409
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(version=1, estado='finalizado')).status_code == 422
    r = client.put(RUTA, headers=cabeceras(), json=cuerpo(version=1, estado='finalizado', fecha_visita='2020-01-01', tecnico='Técnico'))
    assert r.status_code == 200 and r.json()['informe']['historial'][0]['observaciones'] == 'Nota interna'
    assert 'Nota interna' not in client.get('/interno/v1/solicitudes/1', headers=solicitante).text
    with Session() as db:
        assert db.get(Solicitud, 1).estado == 'recibida'


def test_documentos_y_restriccion_mfs(entorno):
    client, Session = entorno
    r = client.post(RUTA + '/documentos', headers=cabeceras(), data={'tipo': 'acta'}, files={'archivo': ('acta.pdf', b'%PDF-1.4 prueba', 'application/pdf')})
    assert r.status_code == 200, r.text
    doc = r.json()['documentos'][0]['id']
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(documentos=[doc, 9999])).status_code == 422
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(documentos=[doc])).status_code == 200
    assert client.get(f'/interno/v1/solicitudes/1/archivos/{doc}', headers=cabeceras('area_tecnica')).status_code == 200
    assert client.get(f'/interno/v1/solicitudes/1/archivos/{doc}', headers=cabeceras(puesto='', clase='solicitante', usuario='1')).status_code == 404
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.programa = 'MFS'; db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(version=1, fecha_visita='2020-01-01')).status_code == 422


@pytest.mark.parametrize(('programa', 'clave'), [('RHF', 'preservacion_2023'), ('PS', 'mantenimiento_2023')])
def test_sobrevivencia_por_modalidad(entorno, programa, clave):
    client, Session = entorno
    with Session() as db:
        db.get(Solicitud, 1).programa = programa
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'sobrevivencia': '0'})).status_code == 422
    with Session() as db:
        db.get(Solicitud, 1).datos_tecnicos = {clave: '2'}
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'sobrevivencia': '0'})).status_code == 200


def test_fecha_futura_y_etapa_no_autorizada(entorno):
    client, Session = entorno
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(fecha_visita='2999-01-01')).status_code == 422
    with Session() as db:
        db.get(Solicitud, 1).estado = 'enviada'
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo()).status_code == 403
