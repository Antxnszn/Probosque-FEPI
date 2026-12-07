from datetime import date

import pytest

from app.config import settings
from app.convocatorias_proxy import aplicar_lectura


@pytest.mark.parametrize(('dia', 'esperado'), [
    (date(2026, 1, 9), 'Recepción próxima'),
    (date(2026, 1, 10), 'Recepción abierta'),
    (date(2026, 1, 20), 'Recepción abierta'),
    (date(2026, 1, 21), 'Recepción cerrada'),
])
def test_hu04_c3_fecha_operacion_y_limites(monkeypatch, dia, esperado):
    monkeypatch.setattr(settings, 'fecha_operacion', dia)
    fila = {'estado': 'publicada', 'vigencia_inicio': '2026-01-10', 'vigencia_fin': '2026-01-20'}
    assert aplicar_lectura(fila)['lectura'] == esperado
