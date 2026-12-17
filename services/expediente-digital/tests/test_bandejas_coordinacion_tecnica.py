import pytest

from app.infraestructura.modelos import Solicitud
from test_validacion_superficie import entorno, cabeceras


@pytest.mark.parametrize('estado', ['enviada', 'subsanacion', 'recibida', 'dictaminada_juridico', 'dictaminada_tecnico', 'resuelta', 'formalizada', 'seguimiento', 'cerrada', 'archivada'])
def test_coordinacion_consulta_etapas_enviadas(entorno, estado):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = estado
        db.commit()
    headers = cabeceras('coordinacion_delegaciones')
    assert client.get('/interno/v1/solicitudes/1', headers=headers).status_code == 200
    assert any(x['id'] == 1 for x in client.get('/interno/v1/solicitudes', headers=headers).json())


def test_coordinacion_no_consulta_borrador_ni_programa(entorno):
    client, Session = entorno
    with Session() as db:
        db.get(Solicitud, 1).estado = 'borrador'
        db.commit()
    headers = cabeceras('coordinacion_delegaciones')
    assert client.get('/interno/v1/solicitudes/1', headers=headers).status_code == 404
    assert not client.get('/interno/v1/solicitudes', headers=headers).json()
    assert client.put('/interno/v1/solicitudes/1/visita', headers=headers, json={'fecha': '2026-12-20', 'lugar': 'Oficina'}).status_code == 403


def test_mfs_no_programa_visita_y_conserva_antecedente(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'MFS'
        fila.lugar_visita = 'Antecedente'
        db.commit()
    headers = cabeceras('area_tecnica')
    respuesta = client.put('/interno/v1/solicitudes/1/visita', headers=headers, json={'fecha': '2026-12-20', 'lugar': 'Oficina'})
    assert respuesta.status_code == 409
    assert client.get('/interno/v1/solicitudes/1', headers=headers).json()['lugar_visita'] == 'Antecedente'


def proyeccion(marca='factible', superficie='9', justificacion='', fundamentacion='Fundamento', operacion='op-1', version=1):
    return {
        'operacion_id': operacion,
        'version': version,
        'marca': marca,
        'estado': 'dictaminada_tecnico',
        'gabinete': {},
        'superficie': superficie,
        'justificacion': justificacion,
        'fundamentacion': fundamentacion,
        'excepciones': '',
        'emisor': 'Área técnica',
        'responsable_id': 7,
    }


@pytest.mark.parametrize(('estado', 'juridico'), [('recibida', ''), ('dictaminada_juridico', 'no_procedente')])
def test_dictamen_tecnico_requiere_procedencia(entorno, estado, juridico):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = estado
        fila.dictamen_juridico = juridico
        db.commit()
    r = client.post('/interno/v1/solicitudes/1/dictamen-tecnico/proyeccion',
                    headers=cabeceras('orquestador', '', 'servicio', '0'), json=proyeccion())
    assert r.status_code == 409


def test_dictamen_tecnico_con_procedencia(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = 'dictaminada_juridico'
        fila.dictamen_juridico = 'procedente'
        db.commit()
    r = client.post('/interno/v1/solicitudes/1/dictamen-tecnico/proyeccion',
                    headers=cabeceras('orquestador', '', 'servicio', '0'), json=proyeccion())
    assert r.status_code == 200, r.text
    assert r.json()['solicitud']['estado'] == 'dictaminada_tecnico'
