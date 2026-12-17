import pytest

from app.infraestructura.modelos import Solicitud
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
    assert client.put('/interno/v1/solicitudes/1/validacion-superficie', headers=cabeceras(), json={'comprobada': '12', 'observaciones': 'Coincide con la visita'}).status_code == 200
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
    datos = {'tramos': [{'concepto': clave, 'zona': 'templada', 'sobrevivencia': '0'}]} if programa == 'RHF' else {'sobrevivencia': '0'}
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos)).status_code == 200


def test_medicion_de_cada_programa(entorno):
    client, Session = entorno
    casos = [
        ('CC', {'zona_forestal': 'templada', 'densidad': '55', 'edad': '6', 'cobertura_natural': '35', 'incendio': 'no', 'compensacion_carbono': 'no'}, None),
        ('PSA', {'zona_forestal': 'templado', 'cobertura_forestal': '42', 'cuenca_alta': '40', 'cuenca_media': '60', 'tala': 'si', 'plagas': 'no', 'incendio': 'no', 'cambio_suelo': 'no', 'clase_agua': 'ninguno'}, None),
        ('RHF', {'cobertura_copa': '38', 'cambio_suelo': 'no', 'tipo_vegetacion': 'Bosque templado', 'zona_climatica': 'templada', 'poligonos': ['0.40', '0.18'], 'tramos': [{'concepto': 'preservacion_2024', 'zona': 'templada', 'sobrevivencia': '62'}]}, {'preservacion_2024': '1.5'}),
        ('PS', {'numero_poligonos': '3', 'preparacion_terreno': 'no', 'area_natural': 'si', 'pinus_patula': 'si', 'sobrevivencia': '40', 'comercializacion': 'no', 'siniestro': 'no', 'especies': 'Pinus patula'}, {'mantenimiento_2024': '3'}),
    ]
    for programa, datos, tecnicos in casos:
        with Session() as db:
            fila = db.get(Solicitud, 1)
            fila.programa = programa
            fila.informe_visita = None
            if tecnicos:
                fila.datos_tecnicos = tecnicos
            db.commit()
        r = client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos))
        assert r.status_code == 200, r.text
        assert r.json()['informe']['datos'] == datos
    with Session() as db:
        db.get(Solicitud, 1).programa = 'PSA'
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(version=1, datos={'clase_agua': 'lago'})).status_code == 422


def test_tramos_de_carbono(entorno):
    client, Session = entorno
    with Session() as db:
        db.get(Solicitud, 1).programa = 'CC'
        db.commit()
    datos = {'incendio': 'no', 'tramos': [
        {'concepto': 'maderable', 'zona': 'templada', 'densidad': '80', 'edad': '9', 'cobertura': '0'},
        {'concepto': 'navideno', 'zona': 'semiarida', 'densidad': '50', 'edad': '4', 'cobertura': '0'},
        {'concepto': 'reforestacion', 'zona': 'tropical', 'densidad': '50', 'edad': '6', 'cobertura': '8'},
    ]}
    r = client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos))
    assert r.status_code == 200, r.text
    assert r.json()['informe']['datos'] == datos
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(version=1, datos={'tramos': [{'concepto': 'agave', 'zona': 'templada'}]})).status_code == 422
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(version=1, datos={'tramos': [{'concepto': 'maderable', 'zona': 'templada'}, {'concepto': 'maderable', 'zona': 'templada'}]})).status_code == 422


def test_tramos_de_los_otros_programas(entorno):
    client, Session = entorno
    casos = [
        ('PSA', {'tramos': [{'concepto': 'templado', 'cobertura': '55'}, {'concepto': 'semiarida', 'cobertura': '40'}]}, None),
        ('RHF', {'cobertura_copa': '38', 'tramos': [{'concepto': 'preservacion_2023', 'zona': 'templada', 'sobrevivencia': '70'}, {'concepto': 'preservacion_2025', 'zona': 'calida', 'sobrevivencia': '40'}]}, {'preservacion_2023': '1', 'preservacion_2025': '2'}),
        ('PS', {'numero_poligonos': '2', 'tramos': [{'concepto': 'mantenimiento_2024', 'sobrevivencia': '50'}]}, {'mantenimiento_2024': '3'}),
    ]
    for programa, datos, tecnicos in casos:
        with Session() as db:
            fila = db.get(Solicitud, 1)
            fila.programa = programa
            fila.informe_visita = None
            fila.datos_tecnicos = tecnicos or {}
            db.commit()
        r = client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos))
        assert r.status_code == 200, r.text
        assert r.json()['informe']['datos'] == datos
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'RHF'
        fila.informe_visita = None
        fila.datos_tecnicos = {}
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'tramos': [{'concepto': 'preservacion_2024', 'sobrevivencia': '70'}]})).status_code == 422
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'PSA'
        fila.informe_visita = None
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'tramos': [{'concepto': 'templado'}, {'concepto': 'templado'}]})).status_code == 422


def test_psahem_no_deja_sumar_mas_de_100_en_la_cuenca_ni_partir_el_volumen(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'PSA'
        fila.informe_visita = None
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'cuenca_alta': '60', 'cuenca_media': '50'})).status_code == 422
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'lluvia': '120'})).status_code == 422
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'cuenca_alta': '40', 'cuenca_media': '60', 'lluvia': '120', 'infiltracion': '25', 'pendiente': '30'})).status_code == 200


def test_restauracion_exige_la_zona_del_concepto_que_entrega_planta(entorno):
    client, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'RHF'
        fila.informe_visita = None
        fila.datos_tecnicos = {'modalidad_dos': '2.5', 'preservacion_2024': '1.5'}
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'cobertura_copa': '38'})).status_code == 422
    datos = {
        'cobertura_copa': '38',
        'zona_climatica': 'templada',
        'tramos': [{'concepto': 'preservacion_2024', 'zona': 'calida', 'sobrevivencia': '62'}],
    }
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos=datos)).status_code == 200
    with Session() as db:
        db.get(Solicitud, 1).informe_visita = None
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'cobertura_copa': '38', 'zona_climatica': 'otra'})).status_code == 422


def test_restauracion_dentro_del_poligono_original(entorno):
    client, Session = entorno
    dentro = [{'lng': 0.7, 'lat': 0.1}, {'lng': 0.9, 'lat': 0.1}, {'lng': 0.9, 'lat': 0.3}]
    fuera = [{'lng': 0.1, 'lat': 0.6}, {'lng': 0.2, 'lat': 0.8}, {'lng': 0.05, 'lat': 0.7}]
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'RHF'
        fila.informe_visita = None
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'dibujo_poligonos': [fuera]})).status_code == 422
    r = client.put(RUTA, headers=cabeceras(), json=cuerpo(datos={'cobertura_copa': '20', 'dibujo_poligonos': [dentro]}))
    assert r.status_code == 200, r.text
    datos = r.json()['informe']['datos']
    assert datos['dibujo_poligonos'] == [dentro]
    assert float(datos['poligonos'][0]) > 0


def test_fecha_futura_y_etapa_no_autorizada(entorno):
    client, Session = entorno
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo(fecha_visita='2999-01-01')).status_code == 422
    with Session() as db:
        db.get(Solicitud, 1).estado = 'enviada'
        db.commit()
    assert client.put(RUTA, headers=cabeceras(), json=cuerpo()).status_code == 403
