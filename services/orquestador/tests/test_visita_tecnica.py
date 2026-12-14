from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual


def test_programar_perfiles_y_responsable_del_servidor(monkeypatch):
    recibidos = []
    async def pedir(method, ruta, cuenta, cuerpo=None, **kwargs):
        recibidos.append(cuerpo)
        return JSONResponse({'ok': True})
    monkeypatch.setattr('app.solicitudes_proxy.pedir', pedir)
    try:
        with TestClient(app) as client:
            for clase, puesto, esperado in [('personal','area_tecnica',200), ('personal','delegacion',403), ('personal','coordinacion_delegaciones',403), ('solicitante','',403)]:
                app.dependency_overrides[cuenta_actual] = lambda clase=clase, puesto=puesto: Cuenta(id=7, nombre='Personal real', correo='prueba@example.test', clase=clase, puesto=puesto, activo=True)
                r = client.put('/api/tramite/v1/solicitudes/1/visita', json={'fecha':'2026-12-20','lugar':'Oficina','responsable_nombre':'Falso'})
                assert r.status_code == esperado
            assert recibidos[0]['responsable_nombre'] == 'Personal real'
    finally:
        app.dependency_overrides.clear()
