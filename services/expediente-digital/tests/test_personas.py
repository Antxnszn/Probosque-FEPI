from datetime import date

import pytest

from app.contratos.solicitudes import PersonaEntrada
from app.general.errores import DatoInvalido
from app.general.postulacion import MENSAJE_MENOR_DE_EDAD, edad_cumplida, personas_validas, validar_nacimiento

HOY = date(2026, 12, 16)


def test_la_edad_son_anios_cumplidos_no_una_resta():
    assert edad_cumplida(date(2008, 12, 17), HOY) == 17
    assert edad_cumplida(date(2008, 12, 16), HOY) == 18
    assert edad_cumplida(date(1990, 1, 1), HOY) == 36


@pytest.mark.parametrize("nacimiento", [date(2008, 12, 17), date(2010, 1, 1)])
def test_rechaza_a_quien_todavia_no_tiene_18(nacimiento):
    with pytest.raises(DatoInvalido, match=MENSAJE_MENOR_DE_EDAD):
        validar_nacimiento(nacimiento, "titular", HOY)


def test_rechaza_una_fecha_futura():
    with pytest.raises(DatoInvalido, match="futura"):
        validar_nacimiento(date(2027, 1, 1), "titular", HOY)


def test_la_denominacion_de_una_persona_juridica_no_es_una_persona_fisica():
    validar_nacimiento(date(2027, 1, 1), "denominacion", HOY)


def test_el_registro_de_personas_aplica_la_misma_regla():
    personas = [
        PersonaEntrada(papel="titular", nombre="Ana", fecha_nacimiento=date(2008, 12, 17)),
    ]
    with pytest.raises(DatoInvalido, match=MENSAJE_MENOR_DE_EDAD):
        list(personas_validas(personas, hoy=HOY))
    personas[0].fecha_nacimiento = date(2008, 12, 16)
    assert [nombre for _, nombre in personas_validas(personas, hoy=HOY)] == ["Ana"]
