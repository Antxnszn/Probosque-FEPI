"""Restricciones arquitectónicas: capas, dependencias, ciclos y registros de programa."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "infra" / "pruebas"))

from arquitectura import comprobar  # noqa: E402


def test_el_servicio_respeta_las_restricciones_arquitectonicas():
    servicio = Path(__file__).resolve().parents[1]
    assert comprobar(servicio) == []
