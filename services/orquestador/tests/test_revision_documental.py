from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual


def test_proxy_solo_areas_revisoras(monkeypatch):
    async def pedir(*args, **kwargs):
        return JSONResponse({'ok': True})
    monkeypatch.setattr('app.solicitudes_proxy.pedir', pedir)
    try:
        with TestClient(app) as client:
            for clase, puesto, esperado in [('personal', 'delegacion', 200), ('personal', 'unidad_juridica', 200),
                                           ('personal', 'area_tecnica', 403), ('solicitante', '', 403)]:
                app.dependency_overrides[cuenta_actual] = lambda clase=clase, puesto=puesto: Cuenta(
                    id=1, clase=clase, puesto=puesto, nombre='Prueba', correo='prueba@example.test', activo=True)
                respuesta = client.put('/api/tramite/v1/solicitudes/1/revision-documental/borrador', json={'documentos': []})
                assert respuesta.status_code == esperado
    finally:
        app.dependency_overrides.clear()
