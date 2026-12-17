from app.general.requisitos_documentales import requisitos_documentales
from app.infraestructura.modelos import DocumentoSolicitud, PersonaSolicitud, Solicitud
from test_validacion_superficie import entorno, cabeceras
import pytest


def persona(papel, ident, curp='', sin_domicilio=False):
    return {'papel': papel, 'id': ident, 'nombre': papel, 'curp': curp, 'sin_domicilio': sin_domicilio}


def evaluar(tipo='persona_fisica', programa='CC', datos=None, personas=None, archivos=None, convocatoria=None, previo=False):
    solicitud = {'tipo': tipo, 'programa': programa, 'datos_tecnicos': datos or {}, 'documentacion_en_probosque': previo}
    return requisitos_documentales(solicitud, personas or [persona('titular', 1), persona('segunda', 2)], archivos or [], convocatoria or [])


def claves(filas):
    return {x['clave']: x for x in filas}


def test_personas_y_domicilio():
    filas = claves(evaluar(personas=[persona('titular', 1, sin_domicilio=True), persona('segunda', 2)]))
    assert filas['comprobante:titular']['obligatorio']
    assert 'comprobante:segunda' not in filas
    assert filas['identificacion:segunda']['obligatorio'] and filas['curp:segunda']['obligatorio']
    assert 'carta_poder' not in filas


def test_personas_sin_capturar_muestran_requisitos_sin_asociar_documento_ajeno():
    filas = claves(requisitos_documentales({'tipo': 'persona_fisica', 'programa': 'CC'}, [],
        [{'clase': 'identificacion', 'persona_id': None, 'nombre': 'ajeno.pdf'}], []))
    assert filas['identificacion:titular']['persona'] == 'titular'
    assert filas['identificacion:titular']['obligatorio']
    assert not filas['identificacion:titular']['cargado']
    assert filas['curp:titular']['obligatorio']
    assert 'identificacion:segunda' not in filas


def test_representacion_y_papeles():
    ps = [persona(x, i) for i, x in enumerate(['titular', 'segunda', 'otorgante', 'representante', 'testigo_1', 'testigo_2'], 1)]
    filas = claves(evaluar(personas=ps, datos={'carta_poder_activa': 'si'}))
    assert filas['carta_poder']['obligatorio'] and filas['identificacion:testigo_1']['obligatorio']
    assert 'carta_poder' not in claves(evaluar(personas=ps, datos={'carta_poder_activa': 'no'}))


def test_personas_juridicas_y_nucleos():
    assert 'acta_constitutiva' in claves(evaluar(tipo='persona_juridica'))
    filas = claves(evaluar(tipo='nucleo_agrario', personas=[persona('titular', 1), persona('secretaria', 2), persona('tesoreria', 3), persona('segunda', 4)]))
    assert all(filas[x]['obligatorio'] for x in ('acta_eleccion', 'acta_predio', 'identificacion:secretaria', 'curp:tesoreria'))
    assert 'identificacion:denominacion' not in filas


@pytest.mark.parametrize(('programa', 'datos', 'presente', 'ausente'), [
    ('CC', {'reforestacion': '5'}, None, 'registro_plantacion'),
    ('CC', {'maderable': '5'}, 'registro_plantacion', 'proyecto_tecnico'),
    ('PSA', {}, None, 'constancia_plantacion'),
    ('RHF', {'modalidad_uno': '5'}, 'proyecto_tecnico', 'constancia_plantacion'),
    ('RHF', {'preservacion_2025': '5'}, None, 'proyecto_tecnico'),
    ('PS', {'superficie_navidad': '5'}, 'constancia_plantacion', 'proyecto_tecnico'),
    ('PS', {'comercial': '5'}, None, 'constancia_plantacion'),
    ('MFS', {'etf_maderable': 'si'}, 'oficio_autorizacion', 'proyecto_tecnico'),
])
def test_programas_y_modalidades(programa, datos, presente, ausente):
    filas = claves(evaluar(programa=programa, datos=datos))
    if presente:
        assert presente in filas
    assert ausente not in filas


def test_identidad_compartida_exige_comprobante_si_cualquier_papel_lo_necesita():
    ps = [persona('titular', 1, 'ABCD010101HDFXXX01'), persona('segunda', 2, 'ABCD010101HDFXXX01', True)]
    ps[1]['nombre'] = ps[0]['nombre']
    assert claves(evaluar(personas=ps))['comprobante:titular']['obligatorio']


def test_conceptos_y_documentos_convocatoria():
    assert claves(evaluar(programa='RHF', datos={'modalidad_uno': '2'}))['proyecto_tecnico']['obligatorio']
    assert not claves(evaluar(programa='RHF', datos={'modalidad_dos': '2'}))['proyecto_tecnico']['obligatorio']
    assert claves(evaluar(programa='PS', datos={'superficie_navidad': '1'}))['constancia_plantacion']['obligatorio']
    certificado = claves(evaluar(programa='PSA'))['certificado_manejo']
    assert not certificado['obligatorio'] and certificado['pendiente_normativo']
    assert claves(evaluar(programa='MFS'))['certificado_fsc']['pendiente_normativo']
    nombres = {fila['clave'] for fila in evaluar(convocatoria=['Documento especial', 'FO-PB-502', 'FO-202A'])}
    assert 'pedido:Documento especial' not in nombres
    assert 'pedido:FO-PB-502' not in nombres
    assert 'pedido:FO-202A' not in nombres
    assert 'fo_pb_502' not in nombres


def test_previos_y_identidad_compartida():
    misma = 'ABCD010101HDFXXX01'
    ps = [persona('titular', 1, misma), persona('segunda', 2, misma)]
    ps[1]['nombre'] = ps[0]['nombre']
    archivos = [{'clase': 'identificacion', 'persona_id': 2, 'nombre': 'ine.pdf'}]
    filas = claves(evaluar(programa='RHF', previo=True, personas=ps, archivos=archivos))
    assert not filas['tenencia']['obligatorio']
    assert 'fo_pb_502' not in filas and filas['curp:titular']['obligatorio']
    assert filas['identificacion:titular']['cargado'] and 'identificacion:segunda' not in filas


def test_requisitos_y_envio_incompleto(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = 'borrador'; fila.documentacion_en_probosque = True
        db.add_all([PersonaSolicitud(solicitud_id=1, papel='titular', nombre='Titular'), PersonaSolicitud(solicitud_id=1, papel='segunda', nombre='Segunda')])
        db.commit()
    cuerpo = {'solicitud_id': 1, 'solicitud': {'tipo': 'persona_fisica', 'programa': 'CC', 'personas': [{'papel': 'titular', 'nombre': 'Titular'}, {'papel': 'segunda', 'nombre': 'Segunda'}]}, 'documentos': ['Requisito adicional']}
    headers = cabeceras(puesto='', clase='solicitante', usuario='1')
    requisitos = client.post('/interno/v1/solicitudes/requisitos-documentales', headers=headers, json=cuerpo)
    assert requisitos.status_code == 200
    assert all(not r['clave'].startswith('pedido:') for r in requisitos.json())
    envio = client.post('/interno/v1/solicitudes/1/enviar', headers=headers, json={'documentos': ['Requisito adicional']})
    assert envio.status_code == 422 and 'Requisito adicional' not in envio.json()['detail']
    with Session() as db:
        assert db.get(Solicitud, 1).estado == 'borrador'


def test_envio_completo_y_poligono_obligatorio(entorno, monkeypatch):
    from app.aplicacion import solicitudes
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = 'borrador'; fila.documentacion_en_probosque = True
        fila.etiqueta = 'propietario'; fila.grupo = 'ninguno'
        fila.declaratoria_sin_litigio = True; fila.aviso_privacidad = True; fila.nombre_predio = 'Predio'
        p1 = PersonaSolicitud(solicitud_id=1, papel='titular', nombre='Titular')
        p2 = PersonaSolicitud(solicitud_id=1, papel='segunda', nombre='Segunda')
        db.add_all([p1, p2]); db.flush()
        for clase, pid in [('identificacion', p1.id), ('curp', p1.id), ('identificacion', p2.id), ('curp', p2.id), ('tenencia', None), ('pedido', None)]:
            db.add(DocumentoSolicitud(solicitud_id=1, clase=clase, persona_id=pid, nombre='Extra' if clase == 'pedido' else clase, ruta='prueba.pdf'))
        fila.wkt = ''; db.commit()
    headers = cabeceras(puesto='', clase='solicitante', usuario='1')
    ruta = '/interno/v1/solicitudes/1/enviar'
    r = client.post(ruta, headers=headers, json={'documentos': ['Extra']})
    assert r.status_code == 422 and 'predio' in r.json()['detail']
    with Session() as db:
        db.get(Solicitud, 1).wkt = 'POLYGON((0 0,1 0,1 1,0 0))'; db.commit()
    monkeypatch.setattr(solicitudes, 'marcar_enviada', lambda db, fila, quien: setattr(fila, 'estado', 'enviada'))
    assert client.post(ruta, headers=headers, json={'documentos': ['Extra']}).status_code == 200


def test_cambio_identidad_conserva_archivo_sin_atribuirlo_a_otra_persona(entorno):
    from app.aplicacion.solicitudes import guardar_personas
    from app.contratos.solicitudes import PersonaEntrada
    _, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        original = PersonaSolicitud(solicitud_id=1, papel='titular', nombre='Persona anterior')
        db.add(original); db.flush()
        db.add(DocumentoSolicitud(solicitud_id=1, clase='identificacion', persona_id=original.id, nombre='anterior.pdf', ruta='anterior.pdf'))
        db.commit()
        fila = db.get(Solicitud, 1)
        guardar_personas(db, fila, [PersonaEntrada(papel='titular', nombre='Otra persona')])
        db.commit()
        fila = db.get(Solicitud, 1)
        vigente = next(p for p in fila.personas if p.papel == 'titular')
        assert vigente.id != original.id
        req = claves(requisitos_documentales(fila, fila.personas, fila.documentos, []))
        assert not req['identificacion:titular']['cargado']
        assert fila.documentos[0].persona_id == original.id
