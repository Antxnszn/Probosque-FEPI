import pytest
from app.main import app
from app.modelos import Cuenta
from app.seguridad import cuenta_actual
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient


@pytest.mark.parametrize("rol", ["area_tecnica", "comite", "administracion_finanzas", "delegacion"])
def test_proxy_de_propuesta_solo_reenvia_filtro_de_convocatoria(rol, monkeypatch):
    llamadas = []

    async def pedir(method, ruta, cuenta, **opciones):
        llamadas.append((method, ruta, cuenta.puesto, opciones))
        return JSONResponse({"detail": "Servicio de evaluación no disponible"}, status_code=503)

    monkeypatch.setattr("app.solicitudes_proxy.pedir", pedir)
    ruta = "/api/tramite/v1/listas/propuesta"
    with TestClient(app) as cliente:
        assert cliente.get(ruta).status_code == 401
        monkeypatch.setitem(
            app.dependency_overrides,
            cuenta_actual,
            lambda: Cuenta(id=7, clase="personal", puesto=rol, activo=True),
        )
        respuesta = cliente.get(ruta + "?convocatoria_id=8&saldo=999&programa=OTRO")
        if rol in {"area_tecnica", "comite"}:
            assert respuesta.status_code == 503
            assert respuesta.json() == {"detail": "Servicio de evaluación no disponible"}
            assert llamadas == [("GET", "/interno/v1/listas/propuesta?convocatoria_id=8", rol, {})]
            assert cliente.get(ruta + "?convocatoria_id=abc").status_code == 422
            assert cliente.get(ruta).status_code == 503
            assert llamadas[-1][1] == "/interno/v1/listas/propuesta"
        else:
            assert respuesta.status_code == 403 and not llamadas
