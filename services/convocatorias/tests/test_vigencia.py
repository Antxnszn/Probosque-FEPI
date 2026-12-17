from datetime import date

import pytest

from app.general.publicacion import lectura
from test_bloque_ii import cabeceras, entrada, entorno as entorno


@pytest.mark.parametrize("dia,esperado", [
    (date(2026, 1, 9), "Recepción próxima"),
    (date(2026, 1, 10), "Recepción abierta"),
    (date(2026, 1, 20), "Recepción abierta"),
    (date(2026, 1, 21), "Recepción cerrada"),
])
def test_hu04_c3_fecha_operacion_y_limites(dia, esperado):
    inicio, fin = date(2026, 1, 10), date(2026, 1, 20)
    assert lectura("publicada", inicio, fin, dia) == esperado
    assert lectura("borrador", inicio, fin, dia) == "Borrador"
    assert lectura("historica", inicio, fin, dia) == "Ejercicio cerrado"


def test_lectura_opcional_se_aplica_solo_a_convocatorias(entorno):
    ruta = "/interno/v1/convocatorias"
    cuenta = cabeceras("convocatorias")
    dia = {**cuenta, "X-Fecha-Operacion":"2026-01-10"}
    fila = entorno.post(ruta, json=entrada(), headers=dia).json()
    assert fila["lectura"] == "Borrador"
    assert "lectura" not in entorno.get(ruta, headers=cuenta).json()[0]
    assert entorno.get(ruta, headers=dia).json()[0]["lectura"] == "Borrador"
    assert entorno.get(ruta, headers={**cuenta,"X-Fecha-Operacion":"invalida"}).status_code == 422
    assert not any("lectura" in p for p in entorno.get("/interno/v1/programas", headers=dia).json())
