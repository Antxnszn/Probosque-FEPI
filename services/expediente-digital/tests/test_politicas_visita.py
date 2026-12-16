from datetime import date
from types import SimpleNamespace

import pytest

from app.general.errores import DatoInvalido
from app.general.visita import validar_medicion
from app.programas.visita import visita_de


@pytest.mark.parametrize("programa, campo, maximo", [
    ("CC", "sitios", 500), ("PSA", "lluvia", 5000), ("PSA", "infiltracion", 1000),
    ("RHF", "plantas_vistas", 100000000), ("PS", "sobrevivencia", 100),
])
def test_mediciones_limite(programa, campo, maximo):
    fila = SimpleNamespace(datos_tecnicos={"mantenimiento_2024": "2"})
    regla = visita_de(programa)
    assert validar_medicion(regla, fila, {campo: maximo}, finalizado=True) == {campo: str(maximo)}
    with pytest.raises(DatoInvalido):
        validar_medicion(regla, fila, {campo: maximo + 1}, finalizado=False)


def test_tramos_modalidad_y_captura_de_gabinete():
    fila = SimpleNamespace(datos_tecnicos={"preservacion_2024": "1"})
    tramo = {"concepto": "preservacion_2024", "sobrevivencia": "98"}
    regla = visita_de("RHF")
    assert validar_medicion(regla, fila, {"tramos": [tramo]}, finalizado=False)["tramos"] == [tramo]
    with pytest.raises(DatoInvalido):
        validar_medicion(regla, fila, {"tramos": [tramo, tramo]}, finalizado=False)
    with pytest.raises(DatoInvalido):
        validar_medicion(visita_de("PS"), fila, {"tramos": [tramo]}, finalizado=False)
    with pytest.raises(DatoInvalido, match="gabinete"):
        validar_medicion(visita_de("MFS"), fila, {}, finalizado=False, fecha=date(2026, 2, 1), hoy=date(2026, 3, 1))
    with pytest.raises(DatoInvalido, match="futura"):
        validar_medicion(regla, fila, {}, finalizado=False, fecha=date(2026, 2, 1), hoy=date(2026, 1, 1))


def test_programa_desconocido_y_nombre_cientifico():
    with pytest.raises(DatoInvalido):
        visita_de("nuevo")
    datos = {"inventario": [{"especie": "  PINUS  hartwegii"}]}
    pieza = validar_medicion(visita_de("CC"), None, datos, finalizado=False)["inventario"][0]
    assert pieza == {"especie": "Pinus hartwegii", "arboles_ha": "0", "diametro": "0", "altura": "0"}
