from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infraestructura.configuracion import settings
from app.infraestructura.base_datos import Base, sesion
from app.infraestructura.documentos.formato_501 import PROGRAMAS, extraer_datos, renderizar_501
from app.main import app
from app.infraestructura.modelos import DocumentoSolicitud, PersonaSolicitud, Solicitud
from app.aplicacion.revision import revision
from app.contratos.solicitudes import MarcaDocumento


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        db.add(Solicitud(cuenta_id=1, convocatoria_id=1, programa='CC', nombre_solicitante='Ana',
                         delegacion='Toluca', estado='enviada', nombre_predio='El pino',
                         personas=[PersonaSolicitud(papel='titular', nombre='Ana')]))
        db.commit()
    def db_prueba():
        with Session() as db:
            yield db
    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, 'archivos_dir', str(tmp_path))
    with TestClient(app) as cliente:
        yield cliente, Session, tmp_path
    app.dependency_overrides.clear()
    engine.dispose()


def headers(usuario='1', clase='solicitante', puesto='solicitante', delegacion=''):
    return {'X-Interno': settings.interno_token, 'X-Usuario-Id': usuario, 'X-Clase': clase,
            'X-Puesto': puesto, 'X-Delegacion': delegacion}


@pytest.mark.parametrize('programa', ['CC', 'PSA', 'RHF', 'PS', 'MFS'])
@pytest.mark.parametrize('tipo', ['persona_fisica', 'persona_juridica', 'nucleo_agrario'])
def test_datos_y_pdf(programa, tipo):
    fila = Solicitud(programa=programa, tipo=tipo, nombre_predio='Predio', municipio='', delegacion='Toluca',
                     etiqueta='', grupo='', datos_tecnicos={'superficie_total': '12.5'},
                     personas=[PersonaSolicitud(papel='titular', nombre='Ana')], refrendos=[])
    datos = extraer_datos(fila)
    assert datos['tecnicos']['superficie_total'] == '12.5'
    assert ('Persona solicitante / Presidente(a)', 'Ana') in datos['personas']
    assert datos['municipio'] == ''
    pdf = renderizar_501(datos)
    assert pdf.startswith(b'%PDF-')
    assert b'PRELIMINAR' in pdf and b'NO V\xc1LIDO PARA TR\xc1MITES OFICIALES' in pdf
    assert PROGRAMAS[programa].encode('latin-1')[:25] in pdf
    assert b'I. Datos generales' in pdf and b'III. Datos' in pdf
    assert b'Nombre, cargo y' in pdf and b'(firma)' in pdf


def test_generacion_acceso_regeneracion_yrevision(entorno):
    cliente, Session, carpeta = entorno
    ruta = '/interno/v1/solicitudes/1/fo-pb-501-preliminar'
    assert cliente.post(ruta).status_code == 401
    assert cliente.post(ruta, headers=headers(usuario='2')).status_code == 404
    assert cliente.post(ruta, headers=headers(usuario='7', clase='personal', puesto='delegacion', delegacion='Texcoco')).status_code == 404
    primero = cliente.post(ruta, headers=headers())
    assert primero.status_code == 200, primero.text
    archivo_id = primero.json()['id']
    segundo = cliente.post(ruta, headers=headers(usuario='7', clase='personal', puesto='delegacion', delegacion='Toluca'))
    assert segundo.status_code == 200 and segundo.json()['id'] == archivo_id
    descarga = f'/interno/v1/solicitudes/1/archivos/{archivo_id}'
    assert cliente.get(descarga, headers=headers(usuario='7', clase='personal', puesto='delegacion', delegacion='Toluca')).content.startswith(b'%PDF-')
    assert cliente.get(descarga, headers=headers(usuario='2')).status_code == 404
    with Session() as db:
        documentos = db.scalars(select(DocumentoSolicitud).where(DocumentoSolicitud.clase == 'fo_pb_501_preliminar')).all()
        assert len(documentos) == 1
        fila = db.get(Solicitud, 1)
        assert fila.estado == 'enviada'
        assert len(revision(fila, [MarcaDocumento(archivo_id=0, correcto=True)])) == 1
    assert len(list(carpeta.rglob('*.pdf'))) == 1
