import pytest
from fastapi import HTTPException
from pydantic import TypeAdapter

from app.infraestructura.clientes import http


@pytest.mark.parametrize("estado, cuerpo, esperado", [
    (200, b"{}", 502), (200, b"[true]", 502), (200, b"no es JSON", 502),
    (302, b"", 502), (404, b"sin JSON", 502), (500, b"", 502), (503, b"", 503),
    (409, b'{"detail":"dato anterior"}', 409), (422, b'{"detail":"fuera de rango"}', 422),
])
def test_no_inventa_resultados_al_fallar_el_proveedor(monkeypatch, estado, cuerpo, esperado):
    monkeypatch.setattr(http, "enviar", lambda *args: (estado, cuerpo))
    with pytest.raises(HTTPException) as error:
        http.evaluar("http://interno", "/calcular", [], TypeAdapter(list[int]))
    assert error.value.status_code == esperado
    if estado == 409:
        assert error.value.detail == "dato anterior"


def test_interrupcion_y_lote_ajeno(monkeypatch):
    def interrumpir(*_args):
        raise TimeoutError

    monkeypatch.setattr(http, "enviar", interrumpir)
    with pytest.raises(HTTPException) as error:
        http.evaluar("http://interno", "/calcular", [], TypeAdapter(list[int]))
    assert error.value.status_code == 503
    with pytest.raises(HTTPException) as ajeno:
        http.verificar_referencias([1, 1], [1, 2])
    assert ajeno.value.status_code == 502
