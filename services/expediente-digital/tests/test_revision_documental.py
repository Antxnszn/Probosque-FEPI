from app.infraestructura.modelos import DocumentoSolicitud, Solicitud
from test_validacion_superficie import entorno, cabeceras


def preparar(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = 'enviada'
        db.add(DocumentoSolicitud(solicitud_id=1, clase='tenencia', nombre='predio.pdf', ruta='predio.pdf'))
        db.commit()
        ident = fila.documentos[0].id
    return client, Session, ident


def test_borrador_estados_privacidad_y_conflicto(entorno):
    client, Session, ident = preparar(entorno)
    ruta = '/interno/v1/solicitudes/1/revision-documental/borrador'
    marca = {'archivo_id': ident, 'correcto': None, 'nota': 'secreto interno', 'version': 0}
    r = client.put(ruta, headers=cabeceras(), json={'documentos': [marca]})
    assert r.status_code == 200
    borrador = r.json()['revision_delegacion'][0]['borrador']
    assert borrador['correcto'] is None and borrador['usuario_id'] == 7 and borrador['fecha'].endswith('+00:00')
    assert client.put(ruta, headers=cabeceras(), json={'documentos': [marca]}).status_code == 409
    marca.update(correcto=True, version=1)
    r = client.put(ruta, headers=cabeceras(), json={'documentos': [marca]})
    assert r.status_code == 200 and r.json()['revision_delegacion'][0]['borrador']['nota'] == 'secreto interno'
    assert len(r.json()['revision_delegacion'][0]['historial']) == 1
    marca['version'] = 2
    r = client.put(ruta, headers=cabeceras(), json={'documentos': [marca]})
    assert len(r.json()['revision_delegacion'][0]['historial']) == 1
    solicitante = cabeceras(puesto='', clase='solicitante', usuario='1')
    for endpoint in ('/interno/v1/solicitudes/1', '/interno/v1/solicitudes'):
        assert 'secreto interno' not in client.get(endpoint, headers=solicitante).text
    with Session() as db:
        assert db.get(Solicitud, 1).estado == 'enviada'


def test_permisos_y_subsanacion(entorno):
    client, Session, ident = preparar(entorno)
    ruta = '/interno/v1/solicitudes/1/revision-documental/borrador'
    cuerpo = {'documentos': [{'archivo_id': ident, 'correcto': False, 'nota': 'interna', 'version': 0}]}
    assert client.put(ruta, headers=cabeceras(delegacion='Texcoco'), json=cuerpo).status_code == 404
    assert client.put(ruta, headers=cabeceras('area_tecnica'), json=cuerpo).status_code == 403
    assert client.put(ruta, headers=cabeceras(puesto='', clase='solicitante', usuario='1'), json=cuerpo).status_code == 403
    r = client.put(ruta, headers=cabeceras(), json=cuerpo)
    assert r.status_code == 200
    documentos = [{'archivo_id': 0, 'correcto': True}, {'archivo_id': ident, 'correcto': False, 'nota': 'interna', 'nota_subsanacion': 'Entrega el documento legible', 'version': 1}]
    datos = {'correccion': '', 'fecha_limite': '2026-12-30', 'documentos': documentos}
    r = client.post('/interno/v1/solicitudes/1/correccion', headers=cabeceras(), json=datos)
    assert r.status_code == 200, r.text
    detalle = client.get('/interno/v1/solicitudes/1', headers=cabeceras(puesto='', clase='solicitante', usuario='1'))
    assert 'Entrega el documento legible' in detalle.text and 'interna' not in detalle.text
    assert detalle.json()['estado'] == 'subsanacion'


def test_compatibilidad_y_aislamiento_area(entorno):
    client, Session, ident = preparar(entorno)
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = 'recibida'
        fila.revision_delegacion = [{'archivo_id': ident, 'correcto': False, 'nota': 'comunicación anterior', 'titulo': 'Predio'}]
        fila.revision_juridica = [{'archivo_id': ident, 'correcto': False, 'nota': 'jurídico histórico', 'titulo': 'Predio'}]
        db.commit()
    r = client.put('/interno/v1/solicitudes/1/revision-documental/borrador', headers=cabeceras('unidad_juridica'), json={'documentos': [{'archivo_id': ident, 'correcto': None, 'nota': 'borrador jurídico', 'version': 0}]})
    assert r.status_code == 200
    assert r.json()['revision_delegacion'][0]['nota'] == 'comunicación anterior'
    respuesta = client.get('/interno/v1/solicitudes/1', headers=cabeceras(puesto='', clase='solicitante', usuario='1'))
    assert 'jurídico histórico' not in respuesta.text and 'borrador jurídico' not in respuesta.text


def test_segunda_ronda_y_datos_de_autoria(entorno):
    client, Session, ident = preparar(entorno)
    ruta = '/interno/v1/solicitudes/1/correccion'
    def datos(motivo):
        return {'correccion': '', 'fecha_limite': '2026-12-30', 'documentos': [
            {'archivo_id': 0, 'correcto': True},
            {'archivo_id': ident, 'correcto': False, 'nota': 'interna', 'nota_subsanacion': motivo, 'usuario_id': 999, 'fecha': 'inventada'}]}
    assert client.post(ruta, headers=cabeceras(), json=datos('Primera comunicación')).status_code == 200
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.estado = 'enviada'; db.commit()
    r = client.post(ruta, headers=cabeceras(), json=datos('Segunda comunicación'))
    assert r.status_code == 200, r.text
    registro = next(x for x in r.json()['revision_delegacion'] if x['archivo_id'] == ident)
    assert registro['usuario_id'] == 7 and registro['fecha'] != 'inventada'
    assert any(x.get('nota_subsanacion') == 'Primera comunicación' for x in registro['historial'])
    solicitante = client.get('/interno/v1/solicitudes/1', headers=cabeceras(puesto='', clase='solicitante', usuario='1')).json()
    assert [x['nota'] for x in solicitante['comunicaciones_subsanacion']] == ['Primera comunicación', 'Segunda comunicación']
    assert 'interna' not in str(solicitante)


def test_rechazo_exige_nota_y_no_publica_legado_desconocido(entorno):
    client, Session, ident = preparar(entorno)
    r = client.post('/interno/v1/solicitudes/1/correccion', headers=cabeceras(), json={
        'fecha_limite': '2026-12-30', 'correccion': 'General', 'documentos': [
            {'archivo_id': 0, 'correcto': True}, {'archivo_id': ident, 'correcto': False, 'nota': '', 'nota_subsanacion': 'Pública'}]})
    assert r.status_code == 422
    with Session() as db:
        fila = db.get(Solicitud, 1); fila.estado = 'subsanacion'; fila.correccion = 'Corrección general'
        fila.revision_delegacion = [{'archivo_id': ident, 'correcto': False, 'titulo': 'Documento', 'nota': 'legado desconocido'}]
        db.commit()
    r = client.get('/interno/v1/solicitudes/1', headers=cabeceras(puesto='', clase='solicitante', usuario='1'))
    assert 'legado desconocido' not in r.text
