from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient


def test_la_consulta_usa_la_sesion_y_conserva_errores_de_visibilidad(monkeypatch):
    ruta = "/api/tramite/v1/solicitudes/3/parametros"
    entrada = {"medicion": {"cobertura_copa": "49"}}

    async def pedir(method, ruta, cuenta, cuerpo):
        assert method == "POST" and ruta == "/interno/v1/solicitudes/3/parametros"
        assert cuenta.delegacion == "Toluca" and cuerpo == entrada
        return JSONResponse({"detail": "La solicitud no existe"}, status_code=404)

    monkeypatch.setattr("app.solicitudes_proxy.pedir", pedir)
    with TestClient(app) as cliente:
        assert cliente.post(ruta, json=entrada).status_code == 401
        monkeypatch.setitem(
            app.dependency_overrides,
            cuenta_actual,
            lambda: Cuenta(id=7, puesto="delegacion", clase="personal", delegacion="Toluca", activo=True),
        )
        respuesta = cliente.post(ruta, json=entrada)
        assert respuesta.status_code == 404 and respuesta.json() == {"detail": "La solicitud no existe"}
