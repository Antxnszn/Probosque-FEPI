from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual


def test_lista_confiable_de_convocatoria(monkeypatch):
    solicitudes = []

    async def convocatoria(*args):
        return ['Requisito de la convocatoria']

    async def pedir(method, ruta, cuenta, cuerpo=None, **kwargs):
        solicitudes.append((method, ruta, cuerpo))
        if method == 'GET':
            return JSONResponse({'convocatoria_id': 1, 'programa': 'CC'})
        return JSONResponse({'ok': True})

    monkeypatch.setattr('app.solicitudes_proxy.convocatoria_abierta', convocatoria)
    monkeypatch.setattr('app.solicitudes_proxy.pedir', pedir)
    app.dependency_overrides[cuenta_actual] = lambda: Cuenta(id=1, nombre='Prueba', correo='prueba@example.test', clase='solicitante', activo=True)
    try:
        with TestClient(app) as client:
            respuesta = client.post('/api/tramite/v1/solicitudes/requisitos-documentales', json={'solicitud': {'convocatoria_id': 1, 'programa': 'CC'}, 'documentos': ['Manipulado']})
            assert respuesta.status_code == 200
            assert solicitudes[-1][2]['documentos'] == ['Requisito de la convocatoria']
            respuesta = client.post('/api/tramite/v1/solicitudes/7/enviar', json={'documentos': []})
            assert respuesta.status_code == 200
            assert solicitudes[-1][2]['documentos'] == ['Requisito de la convocatoria']
    finally:
        app.dependency_overrides.clear()
