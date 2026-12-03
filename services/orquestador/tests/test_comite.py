from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse

from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual


def cuenta(puesto):
    return Cuenta(id=7, nombre='Usuario', correo='usuario@ejemplo.test', clase='personal', puesto=puesto, activo=True)


def test_permisos_del_proxy(monkeypatch):
    async def pedir(*args, **kwargs):
        return JSONResponse({'ok': True})
    monkeypatch.setattr('app.solicitudes_proxy.pedir', pedir)
    client = TestClient(app)
    try:
        assert client.get('/api/tramite/v1/comite/solicitudes').status_code == 401
        app.dependency_overrides[cuenta_actual] = lambda: cuenta('area_tecnica')
        assert client.get('/api/tramite/v1/comite/solicitudes').status_code == 403
        assert client.get('/api/tramite/v1/comite/solicitudes/1').status_code == 403
        campos = {'resultado': 'aprobada', 'numero_sesion': '1', 'acuerdo': '1', 'fecha_resolucion': '2026-12-03', 'motivo': 'Fundamento'}
        assert client.post('/api/tramite/v1/comite/solicitudes/1/resolucion', data=campos, files={'archivo': ('a.pdf', b'%PDF-1.4', 'application/pdf')}).status_code == 403
        app.dependency_overrides[cuenta_actual] = lambda: cuenta('comite')
        assert client.get('/api/tramite/v1/comite/solicitudes').status_code == 200
        assert client.post('/api/tramite/v1/comite/solicitudes/1/resolucion', data=campos, files={'archivo': ('a.pdf', b'%PDF-1.4', 'application/pdf')}).status_code == 200
    finally:
        app.dependency_overrides.clear()
