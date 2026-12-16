"""Restricciones arquitectónicas: capas, dependencias, ciclos, registros y montaje."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "infra" / "pruebas"))

from arquitectura import autocomprobar, comprobar  # noqa: E402

SERVICIO = Path(__file__).resolve().parents[1]


def test_el_servicio_respeta_las_restricciones_arquitectonicas():
    assert comprobar(SERVICIO) == []


def test_las_violaciones_controladas_se_detectan():
    assert autocomprobar(SERVICIO) == []
