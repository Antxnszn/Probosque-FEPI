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
            Solicitud(cuenta_id=2, convocatoria_id=1, programa='CC', nombre_solicitante='Diego Nava', nombre_predio='El Ocotal', delegacion='Toluca', municipio='Atizapan', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=3, convocatoria_id=1, programa='PSA', nombre_solicitante='Elena Cruz', nombre_predio='Agua Bendita', delegacion='Toluca', municipio='Ocoyoacac', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=1, convocatoria_id=1, programa='PS', nombre_solicitante='Carmen Ruiz', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
            Solicitud(cuenta_id=4, convocatoria_id=1, programa='RHF', nombre_solicitante='Rosa Lara', delegacion='Toluca', estado='dictaminada_tecnico', dictamen_juridico='procedente', dictamen_tecnico='factible'),
        ])
        db.commit()

    def db_prueba():
        with Session() as db:
            yield db

    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def cabecera(puesto, usuario, clase='personal'):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': usuario, 'X-Clase': clase, 'X-Puesto': puesto}


def resolver(cliente, identificador, resultado):
    return cliente.post(
        f'/interno/v1/comite/solicitudes/{identificador}/resolucion',
        headers=cabecera('comite', '7'),
        data={'resultado': resultado, 'numero_sesion': 'S-1', 'acuerdo': 'A-1', 'fecha_resolucion': date.today().isoformat(), 'motivo': 'Fundamento', 'observaciones': ''},
        files={'archivo': ('acuerdo.pdf', BytesIO(PDF), 'application/pdf')},
    )


def formalizar(cliente, identificador):
    resolver(cliente, identificador, 'aprobada')
    return cliente.post(
        f'/interno/v1/finanzas/solicitudes/{identificador}/contrato',
        headers=cabecera('administracion_finanzas', '4'),
        data={'formalizado': 'si', 'clabe': '012345678901234567'},
        files=[
            ('compromisos', (None, 'Conservar la superficie del contrato.')),
            ('archivo', ('contrato.pdf', BytesIO(PDF), 'application/pdf')),
            ('metas', ('metas.pdf', BytesIO(PDF), 'application/pdf')),
        ],
    )


def aprobar_informe(cliente, identificador, usuario, clave):
    cliente.post(
        f'/interno/v1/solicitudes/{identificador}/informe',
        headers=cabecera('solicitante', usuario, 'solicitante'),
        data={'clave': clave},
        files=[('archivo', ('informe.pdf', BytesIO(PDF), 'application/pdf'))],
    )
    return cliente.post(
        f'/interno/v1/seguimiento/solicitudes/{identificador}/informe',
        headers=cabecera('seguimiento', '8'),
        data={'marca': 'completo', 'correccion': ''},
    )


def cerrar(cliente, identificador, tipo):
    return cliente.post(
        f'/interno/v1/seguimiento/solicitudes/{identificador}/cierre',
        headers=cabecera('seguimiento', '8'),
        data={'tipo': tipo},
    )


def avisos_de_pago(identificador):
    from datetime import datetime
    from app.infraestructura.modelos import DocumentoSolicitud, PedidoPago
    generador = app.dependency_overrides[sesion]()
    db = next(generador)
    try:
        doc = DocumentoSolicitud(
            solicitud_id=identificador, nombre='oficio-1.pdf', clase='oficio_pago', titulo='Oficio',
            ruta='oficio-1.pdf', creado_en=datetime.utcnow(),
        )
        db.add(doc)
        db.flush()
        db.add(PedidoPago(
            solicitud_id=identificador, orden=1, porcentaje=100, monto='1.00', medio='transferencia',
            estado='avisado', oficio_id=doc.id, fecha_aviso=date.today(), usuario_id=8, creado_en=datetime.utcnow(),
        ))
        db.commit()
    finally:
        generador.close()


def test_el_cierre_deja_los_tres_archivos_y_la_queja_se_responde(entorno):
    cliente = entorno
    assert formalizar(cliente, 1).status_code == 201
    assert formalizar(cliente, 2).status_code == 201
    assert resolver(cliente, 3, 'no_aprobada').status_code == 201
    assert resolver(cliente, 4, 'lista_espera').status_code == 201
    assert cerrar(cliente, 1, 'cierre').status_code == 422
    aprobar_informe(cliente, 1, '2', 'fo_pb_509_a')
    assert cliente.post(
        '/interno/v1/seguimiento/solicitudes/1/cierre',
        headers=cabecera('administracion_finanzas', '4'),
        data={'tipo': 'cierre'},
    ).status_code == 403
    assert cerrar(cliente, 1, 'otra').status_code == 422
    avisos_de_pago(1)
    cierre = cerrar(cliente, 1, 'cierre')
    assert cierre.status_code == 200
    assert cierre.json()['estado'] == 'cerrada'
    assert cierre.json()['cierre']['tipo'] == 'cierre'
    assert cierre.json()['cierre']['texto'] == 'El apoyo quedó en cierre.'
    assert [pieza['titulo'] for pieza in cierre.json()['cierre']['archivos']] == ['Expediente de pagos', 'Expediente del predio', 'Expediente administrativo']
    assert all(pieza['documento_id'] for pieza in cierre.json()['cierre']['archivos'])
    assert cerrar(cliente, 1, 'terminacion').status_code == 409
    vacia = cliente.get('/interno/v1/archivo/solicitudes', headers=cabecera('delegacion', '5'))
    assert vacia.status_code == 403
    archivo = cliente.get('/interno/v1/archivo/solicitudes', headers=cabecera('gestion_documental', '9'))
    assert archivo.status_code == 200
    assert [fila['id'] for fila in archivo.json()] == [1]
    documento = archivo.json()[0]['cierre']['archivos'][0]['documento_id']
    descarga = cliente.get(f'/interno/v1/solicitudes/1/archivos/{documento}', headers=cabecera('uippe', '10'))
    assert descarga.status_code == 200
    assert descarga.content.startswith(b'%PDF-')
    for clave in ('informe', 'facturas', 'listas_raya', 'fotografias'):
        cliente.post(
            '/interno/v1/solicitudes/2/informe',
            headers=cabecera('solicitante', '3', 'solicitante'),
            data={'clave': clave},
            files=[('archivo', ('informe.pdf', BytesIO(PDF), 'application/pdf'))],
        )
    visita = cliente.post(
        '/interno/v1/delegacion/seguimiento/2/visitas',
        headers={**cabecera('delegacion', '5'), 'X-Delegacion': 'Toluca'},
        data={'fecha': '2026-11-01'},
        files=[('archivo', ('minuta.pdf', BytesIO(PDF), 'application/pdf'))],
    )
    visita_id = visita.json()['periodo']['visitas'][0]['id']
    cliente.post(
        f'/interno/v1/delegacion/seguimiento/2/visitas/{visita_id}',
        headers={**cabecera('delegacion', '5'), 'X-Delegacion': 'Toluca'},
        data={'cierre': 'si'},
    )
    aprobar = cliente.post(
        '/interno/v1/seguimiento/solicitudes/2/informe',
        headers=cabecera('seguimiento', '8'),
        data={'marca': 'completo'},
    )
    assert aprobar.status_code == 200
    reintegro = cerrar(cliente, 2, 'reintegro')
    assert reintegro.status_code == 422
    assert cliente.post(
        '/interno/v1/quejas',
        headers=cabecera('solicitante', '1', 'solicitante'),
        data={'solicitud_id': '3', 'texto': 'No me atendieron.'},
    ).status_code == 422
    assert cliente.post(
        '/interno/v1/quejas',
        headers=cabecera('solicitante', '9', 'solicitante'),
        data={'solicitud_id': '1', 'texto': 'No me atendieron.'},
    ).status_code == 404
    queja = cliente.post(
        '/interno/v1/quejas',
        headers=cabecera('solicitante', '2', 'solicitante'),
        data={'solicitud_id': '1', 'texto': 'El pago tardó.'},
    )
    assert queja.status_code == 200
    assert queja.json()['nombre'] == 'Diego Nava'
    assert queja.json()['programa'] == 'CC'
    assert queja.json()['nombre_predio'] == 'El Ocotal'
    assert cliente.get('/interno/v1/quejas', headers=cabecera('seguimiento', '8')).status_code == 403
    organo = cliente.get('/interno/v1/quejas', headers=cabecera('organo_control', '11'))
    assert organo.json()[0]['texto'] == 'El pago tardó.'
    respuesta = cliente.post(
        f"/interno/v1/quejas/{queja.json()['id']}/respuesta",
        headers=cabecera('organo_control', '11'),
        data={'respuesta': 'El pago ya está registrado.'},
    )
    assert respuesta.status_code == 200
    assert cliente.post(
        f"/interno/v1/quejas/{queja.json()['id']}/respuesta",
        headers=cabecera('organo_control', '11'),
        data={'respuesta': 'Otra respuesta.'},
    ).status_code == 409
    propias = cliente.get('/interno/v1/quejas', headers=cabecera('solicitante', '2', 'solicitante'))
    assert propias.json()[0]['respuesta'] == 'El pago ya está registrado.'
    tabla = cliente.get('/interno/v1/indicadores', headers=cabecera('uippe', '10'))
    assert tabla.status_code == 200
    assert [fila['programa'] for fila in tabla.json()] == ['CC', 'PSA', 'RHF', 'PS', 'MFS']
    por_programa = {fila['programa']: fila for fila in tabla.json()}
    assert por_programa['CC']['beneficiario'] == 1
    assert por_programa['PSA']['beneficiario'] == 1
    assert por_programa['RHF']['lista_espera'] == 1
    assert por_programa['PS']['fuera'] == 1
    assert 'hectareas' not in por_programa['CC']
    nombres_cc = [item['nombre'] for item in por_programa['CC']['disponibles']]
    assert 'Hectáreas conservadas' in nombres_cc
    assert por_programa['CC']['disponibles'][nombres_cc.index('Toneladas de bióxido de carbono')]['valor'] == 'Sin muestreo'
    assert por_programa['PSA']['disponibles'][1]['nombre'] == 'Volumen potencial infiltrado'
    assert por_programa['RHF']['disponibles'][1]['nombre'] == 'Plantas vistas'
    assert por_programa['CC']['padron'][0]['nombre'] == 'Diego Nava'
    assert cliente.get('/interno/v1/indicadores', headers=cabecera('seguimiento', '8')).status_code == 403


def test_el_cierre_usa_las_mismas_marcas_publicadas_que_los_pedidos(entorno, monkeypatch):
    # H03: el cierre no cotiza con otra fórmula; recibe la marca de lista publicada.
    from datetime import datetime
    from app.aplicacion import cierre as modulo_cierre
    from app.infraestructura.modelos import MovimientoPresupuesto

    generador = app.dependency_overrides[sesion]()
    db = next(generador)
    try:
        db.add(MovimientoPresupuesto(
            programa='CC', tipo='lista_publicada', monto=500, fecha=date(2026, 2, 1),
            motivo='Publicación de prueba', acuerdo='A-1', sesion='S-1', usuario_id=7,
            creado_en=datetime.utcnow(), detalle={'solicitudes': {'1': 500}},
        ))
        db.commit()
    finally:
        generador.close()

    capturado = {}

    def planes(filas, marcas):
        capturado['marcas'] = marcas
        return {}

    monkeypatch.setattr(modulo_cierre, 'planes_de_pago', planes)
    respuesta = entorno.get('/interno/v1/seguimiento/archivo', headers=cabecera('seguimiento', '8'))
    assert respuesta.status_code == 200
    assert capturado['marcas']['CC'] == {'1': 500}
    assert all(marcas == {} for programa, marcas in capturado['marcas'].items() if programa != 'CC')
