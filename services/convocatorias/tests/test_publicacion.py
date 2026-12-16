from datetime import date

import pytest

from app.general.listas import historico, listar_versiones
from app.general.publicacion import validar_anexo, validar_programas, validar_publicacion
from app.programas import ConvocatoriaInvalida, programa_de


@pytest.mark.parametrize("clave", ["CC", "PSA", "RHF", "PS", "MFS"])
def test_catalogo_anexo_y_publicacion_en_un_solo_dia(clave):
    assert programa_de(clave).clave == clave
    assert validar_programas([clave, clave]) == [clave]
    assert validar_anexo(" PDF ", "material", clave, {clave}) == ("PDF", clave)
    dia = date(2026, 2, 1)
    validar_publicacion("Título", dia, dia, [clave], True, "Texto")


@pytest.mark.parametrize("clave", ["", "OTRO", "PSAHEM", "cc"])
def test_no_hay_programa_por_defecto(clave):
    with pytest.raises(ConvocatoriaInvalida, match="cinco"):
        validar_programas([clave])


def test_historico_y_orden_de_programas():
    anterior = {"beneficiarios": [], "pdf_id": 1}
    vigente = {"pdf_id": 2, "sesion": "S2"}
    nuevo = {"vigente": vigente, "anteriores": [anterior, None]}
    assert historico(anterior) == [anterior]
    assert historico(nuevo) == [vigente, anterior]
    filas = listar_versiones({"PS": anterior, "RHF": nuevo})
    assert [fila["programa"] for fila in filas] == ["RHF", "PS"]
    assert filas[0]["anteriores"][0]["pdf_id"] == 1
    assert filas[1]["vigente"]["tipo"] == "primera"
