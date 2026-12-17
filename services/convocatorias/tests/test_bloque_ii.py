from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infraestructura.configuracion import settings
from app.infraestructura.base_datos import Base, sesion
from app.main import app


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    def prueba():
        with Session() as db:
            yield db

    app.dependency_overrides[sesion] = prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()
    engine.dispose()


def cabeceras(puesto='', clase='personal'):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': '1', 'X-Clase': clase, 'X-Puesto': puesto}


def entrada(**cambios):
    return {'titulo': 'Convocatoria', 'texto': 'Texto', 'vigencia_inicio': '2026-01-01',
            'vigencia_fin': '2026-01-31', 'programas': ['CC'], 'documentos': ['Identificación'], **cambios}


def crear(cliente, **cambios):
    respuesta = cliente.post('/interno/v1/convocatorias', headers=cabeceras('convocatorias'), json=entrada(**cambios))
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()['id']


def pdf(cliente, ident):
    return cliente.post(f'/interno/v1/convocatorias/{ident}/pdf', headers=cabeceras('convocatorias'),
                        files={'pdf': ('convocatoria.pdf', b'%PDF-1.4\n%%EOF', 'application/pdf')})


def publicar(cliente, ident, puesto='convocatorias'):
    return cliente.post(f'/interno/v1/convocatorias/{ident}/publicar', headers=cabeceras(puesto))


def anexo(cliente, ident, tipo='material', programa='', nombre='Archivo', puesto='convocatorias'):
    return cliente.post(f'/interno/v1/convocatorias/{ident}/anexos', headers=cabeceras(puesto),
                       data={'nombre': nombre, 'tipo': tipo, 'programa': programa},
                       files={'archivo': ('archivo.pdf', b'%PDF-1.4\n%%EOF', 'application/pdf')})


def test_hu04_c1_y_hu05_c1_borradores_solo_convocatorias(entorno):
    ident = crear(entorno)
    for puesto in ('', 'delegacion', 'comite'):
        assert entorno.get('/interno/v1/convocatorias', headers=cabeceras(puesto)).json() == []
        assert entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras(puesto)).status_code == 404
    assert entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras('super_admin')).status_code == 200
    assert entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras('convocatorias')).json()['estado'] == 'borrador'


def test_hu04_c2_c4_y_hu06_c1_consulta_completa(entorno):
    ident = crear(entorno)
    assert pdf(entorno, ident).status_code == 200
    assert anexo(entorno, ident, programa='CC').status_code == 200
    assert publicar(entorno, ident).status_code == 200
    fila = entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras('', '')).json()
    assert fila['titulo'] == 'Convocatoria' and fila['texto'] == 'Texto'
    assert {p['clave'] for p in fila['programas']} == {'CC'}
    assert fila['documentos'] == ['Identificación'] and fila['tiene_pdf']
    assert fila['anexos'][0]['nombre'] == 'Archivo'
    assert entorno.get(f'/interno/v1/convocatorias/{ident}/pdf', headers=cabeceras('', '')).status_code == 200
    assert entorno.get('/interno/v1/convocatorias', headers=cabeceras('', '')).json()[0]['id'] == ident


def test_hu05_c2_c3_c4_c5_c6_borrador(entorno):
    h = cabeceras('convocatorias')
    assert entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(vigencia_fin='2025-12-31')).status_code == 422
    assert entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(programas=['inexistente'])).status_code == 422
    assert entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(programas=['CC', 'PSA'], titulo='Dos programas')).status_code == 422
    assert entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(titulo=' ')).status_code == 422
    ident = crear(entorno, documentos=['Identificación', 'Constancia'])
    ruta = f'/interno/v1/convocatorias/{ident}'
    assert entorno.get(ruta, headers=h).json()['documentos'] == ['Identificación', 'Constancia']
    assert entorno.patch(ruta, headers=h, json={'titulo': 'Corregida', 'documentos': ['Registro']}).json()['documentos'] == ['Registro']
    for puesto in ('super_admin', 'delegacion', 'comite'):
        assert entorno.post('/interno/v1/convocatorias', headers=cabeceras(puesto), json=entrada()).status_code == 403
        assert entorno.patch(ruta, headers=cabeceras(puesto), json={'titulo': 'No'}).status_code == 403
        assert entorno.delete(ruta, headers=cabeceras(puesto)).status_code == 403
    assert entorno.delete(ruta, headers=h).status_code == 200
    assert entorno.get(ruta, headers=h).status_code == 404


@pytest.mark.parametrize('faltante', ['texto', 'pdf'])
def test_hu06_c2_no_publica_si_falta_requisito(entorno, faltante):
    cambios = {'texto': '', 'documentos': []}
    ident = crear(entorno, **({faltante: cambios[faltante]} if faltante != 'pdf' else {}))
    if faltante != 'pdf':
        assert pdf(entorno, ident).status_code == 200
    assert publicar(entorno, ident).status_code == 422
    assert entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras('convocatorias')).json()['estado'] == 'borrador'


def test_el_programa_es_obligatorio_desde_la_creacion(entorno):
    h = cabeceras('convocatorias')
    assert entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(programas=[])).status_code == 422
    ident = crear(entorno)
    ruta = f'/interno/v1/convocatorias/{ident}'
    assert entorno.patch(ruta, headers=h, json={'programas': []}).status_code == 422
    assert entorno.get(ruta, headers=h).json()['programas'][0]['clave'] == 'CC'


def test_hu06_c3_c4_editar_publicada_y_permisos(entorno):
    ident = crear(entorno)
    assert entorno.post(f'/interno/v1/convocatorias/{ident}/pdf', headers=cabeceras('convocatorias'),
                        files={'pdf': ('falso.pdf', b'no es pdf', 'application/pdf')}).status_code == 422
    assert pdf(entorno, ident).status_code == 200
    assert publicar(entorno, ident, 'delegacion').status_code == 403
    assert publicar(entorno, ident).status_code == 200
    ruta = f'/interno/v1/convocatorias/{ident}'
    assert entorno.patch(ruta, headers=cabeceras('convocatorias'), json={'texto': 'Texto nuevo', 'documentos': ['Nuevo']}).status_code == 409
    assert entorno.delete(ruta, headers=cabeceras('convocatorias')).status_code == 409


def test_un_programa_solo_tiene_una_convocatoria(entorno):
    h = cabeceras('convocatorias')
    ident = crear(entorno, programas=['CC'])
    repetida = entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(programas=['CC'], titulo='Otra'))
    assert repetida.status_code == 422
    assert 'Capturando Carbono' in repetida.json()['detail']
    assert entorno.post('/interno/v1/convocatorias', headers=h, json=entrada(programas=['PSA'])).status_code == 200
    assert entorno.patch(f'/interno/v1/convocatorias/{ident}', headers=h, json={'programas': ['CC']}).status_code == 200
    otra = crear(entorno, programas=['RHF'])
    cambio = entorno.patch(f'/interno/v1/convocatorias/{otra}', headers=h, json={'programas': ['CC']})
    assert cambio.status_code == 422


def test_anexo_vacio_sigue_422_y_el_programa_de_la_convocatoria_entra(entorno):
    ident = crear(entorno)
    vacio = anexo(entorno, ident, programa='')
    assert vacio.status_code == 422
    assert 'programa' in vacio.json()['detail']
    assert anexo(entorno, ident, programa='CC').status_code == 200


def test_hu07_c1_a_c5_anexos_y_flujo_comite(entorno):
    ident = crear(entorno)
    assert pdf(entorno, ident).status_code == 200
    assert anexo(entorno, ident, programa='MFS').status_code == 422
    assert anexo(entorno, ident, tipo='resultado', programa='CC', nombre='Resultado CC').status_code == 422
    assert anexo(entorno, ident, nombre='Material general').status_code == 422
    assert anexo(entorno, ident, programa='CC', nombre='Material CC').status_code == 200
    assert anexo(entorno, ident, puesto='delegacion', programa='CC').status_code == 403
    assert publicar(entorno, ident).status_code == 200
    comite = entorno.post(f'/interno/v1/convocatorias/{ident}/resultado', headers=cabeceras('comite'),
                          files={'archivo': ('lista.pdf', b'%PDF-1.4\n%%EOF', 'application/pdf')})
    assert comite.status_code == 200
    assert entorno.post(f'/interno/v1/convocatorias/{ident}/resultado', headers=cabeceras('comite'),
                        files={'archivo': ('lista.pdf', b'%PDF-1.4\n%%EOF', 'application/pdf')}).status_code == 200
    fila = entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras('', '')).json()
    assert {(a['nombre'], a['tipo'], a['programa']) for a in fila['anexos']} == {('Material CC', 'material', 'CC')}
    assert fila['resultado']['nombre'] == 'Resultados del comité'
    ident_anexo = next(a['id'] for a in fila['anexos'] if a['nombre'] == 'Material CC')
    ruta = f'/interno/v1/convocatorias/{ident}/anexos/{ident_anexo}'
    assert entorno.delete(ruta, headers=cabeceras('delegacion')).status_code == 403
    assert entorno.delete(ruta, headers=cabeceras('convocatorias')).status_code == 409
    assert entorno.get(ruta + '/archivo', headers=cabeceras('', '')).status_code == 200


def test_la_misma_publicacion_no_se_duplica(entorno):
    import base64

    ident = crear(entorno)
    assert pdf(entorno, ident).status_code == 200
    assert publicar(entorno, ident).status_code == 200
    cuerpo = {
        'programa': 'CC',
        'nombre_programa': '',
        'beneficiarios': [],
        'espera': [],
        'no_factibles': [],
        'pdf_base64': base64.b64encode(b'%PDF-1.4\n%%EOF').decode(),
        'tipo': 'primera',
        'sesion': 'S-1',
        'acuerdo': 'A-1',
        'fecha': '2026-01-10',
    }
    h = {**cabeceras('comite'), 'X-Operacion-ID': 'op-lista-0001'}
    primera = entorno.post(f'/interno/v1/convocatorias/{ident}/listas', headers=h, json=cuerpo)
    assert primera.status_code == 200, primera.text
    otra_huella = {**cuerpo, 'pdf_base64': base64.b64encode(b'%PDF-1.4\n%%EOF distinto').decode()}
    segunda = entorno.post(f'/interno/v1/convocatorias/{ident}/listas', headers=h, json=otra_huella)
    assert segunda.status_code == 200, segunda.text
    vigente = primera.json()['listas'][0]['vigente']
    repetida = segunda.json()['listas'][0]
    assert repetida['vigente']['pdf_id'] == vigente['pdf_id']
    assert repetida['anteriores'] == []


def test_cerrar_el_ejercicio_deja_consultar_la_historica_y_abrir_otra(entorno):
    ident = crear(entorno)
    assert pdf(entorno, ident).status_code == 200
    assert publicar(entorno, ident).status_code == 200
    repetida = entorno.post('/interno/v1/convocatorias', headers=cabeceras('convocatorias'), json=entrada())
    assert repetida.status_code == 422
    cerrada = entorno.post(
        f'/interno/v1/convocatorias/{ident}/cerrar',
        headers={**cabeceras('uippe'), 'X-Fecha-Operacion': '2026-06-01'},
    )
    assert cerrada.status_code == 200, cerrada.text
    assert cerrada.json()['estado'] == 'historica'
    assert cerrada.json()['lectura'] == 'Ejercicio cerrado'
    otra = crear(entorno)
    assert otra != ident
    consulta = entorno.get(f'/interno/v1/convocatorias/{ident}', headers=cabeceras('', 'solicitante'))
    assert consulta.status_code == 200 and consulta.json()['estado'] == 'historica'
    todas = entorno.get('/interno/v1/convocatorias', headers=cabeceras('convocatorias')).json()
    assert {fila['id'] for fila in todas} == {ident, otra}
