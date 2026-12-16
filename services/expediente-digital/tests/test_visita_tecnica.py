from test_validacion_superficie import entorno, cabeceras
from app.infraestructura.modelos import Solicitud


def test_programar_reprogramar_y_permisos(entorno):
    client, Session = entorno
    ruta = '/interno/v1/solicitudes/1/visita'
    datos = {'fecha': '2026-12-20', 'lugar': 'Oficina regional', 'hora': '10:30', 'tecnico': 'Personal técnico', 'indicaciones': 'Traer identificación', 'responsable_nombre': 'Técnico de prueba'}
    assert client.put(ruta, headers=cabeceras('delegacion'), json=datos).status_code == 403
    assert client.put(ruta, headers=cabeceras(puesto='', clase='solicitante', usuario='1'), json=datos).status_code == 403
    assert client.put(ruta, headers=cabeceras('coordinacion_delegaciones'), json=datos).status_code == 403
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.estado = 'enviada'; db.commit()
    assert client.put(ruta, headers=cabeceras('area_tecnica'), json=datos).status_code in (404, 409)
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.estado = 'recibida'; fila.lugar_visita = 'Lugar de recepción';
        from datetime import date
        fila.fecha_visita = date(2026, 12, 15); db.commit()
    assert client.put(ruta, headers=cabeceras('area_tecnica'), json={**datos, 'lugar': ' '}).status_code == 422
    assert client.put(ruta, headers=cabeceras('area_tecnica'), json={**datos, 'hora': '26:00'}).status_code == 422
    primera = client.put(ruta, headers=cabeceras('area_tecnica'), json=datos)
    assert primera.status_code == 200, primera.text
    assert primera.json()['fecha_visita'] == '2026-12-20' and primera.json()['estado'] == 'recibida'
    assert primera.json()['cita_visita']['historial'][0]['lugar'] == 'Lugar de recepción'
    doc1 = primera.json()['cita_visita']['comprobante_id']
    repetida = client.put(ruta, headers=cabeceras('area_tecnica'), json=datos)
    assert repetida.json()['cita_visita']['comprobante_id'] == doc1
    assert len(repetida.json()['cita_visita']['historial']) == 1
    segunda = client.put(ruta, headers=cabeceras('area_tecnica'), json={**datos, 'fecha': '2026-12-21'})
    assert segunda.status_code == 200
    doc2 = segunda.json()['cita_visita']['comprobante_id']
    assert doc1 != doc2 and segunda.json()['cita_visita']['historial'][-1]['comprobante_id'] == doc1
    solicitante = cabeceras(puesto='', clase='solicitante', usuario='1')
    assert client.get('/interno/v1/solicitudes/1', headers=solicitante).json()['fecha_visita'] == '2026-12-21'
    assert client.get(f'/interno/v1/solicitudes/1/archivos/{doc1}', headers=solicitante).status_code == 200
    pdf = client.get(f'/interno/v1/solicitudes/1/archivos/{doc2}', headers=solicitante)
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF') and b'21/12/2026' in pdf.content
    assert client.get(f'/interno/v1/solicitudes/1/archivos/{doc2}', headers=cabeceras(puesto='', clase='solicitante', usuario='2')).status_code == 404
    assert client.get('/interno/v1/solicitudes/1', headers=cabeceras('coordinacion_delegaciones')).status_code == 200
