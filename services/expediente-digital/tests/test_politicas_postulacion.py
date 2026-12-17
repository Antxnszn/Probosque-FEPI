from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.general.errores import DatoInvalido
from app.general.postulacion import datos_tecnicos
from app.programas.postulacion import postulacion_de
from app.general.superficie_solicitud import limite_superficie, superficie_declarada


@pytest.mark.parametrize("clave", ["", "OTRO", "PSAHEM", None])
def test_no_hay_programa_predeterminado(clave):
    with pytest.raises(DatoInvalido):
        postulacion_de(clave)


@pytest.mark.parametrize("programa, minimo, maximo", [("CC", "1", "200"), ("RHF", "0.25", None)])
def test_limites_inclusivos(programa, minimo, maximo):
    fila = SimpleNamespace(programa=programa, superficie_ha="0.5")
    assert limite_superficie(fila, Decimal(minimo)) is None
    assert limite_superficie(fila, Decimal(minimo) - Decimal("0.001"))
    if maximo:
        assert limite_superficie(fila, Decimal(maximo)) is None
        assert limite_superficie(fila, Decimal(maximo) + 1)


def test_ps_no_confunde_superficie_mixta_y_mantenimiento():
    datos = {"superficie_navidad": "1"}
    fila = SimpleNamespace(programa="PS", datos_tecnicos=datos)
    assert superficie_declarada(fila) == ("superficie_navidad", Decimal(1))
    datos["mantenimiento_2024"] = "1"
    assert superficie_declarada(fila) == (None, None)


def test_psa_compara_ambas_superficies_del_convenio():
    validar = postulacion_de("PSA").validar_convenio
    datos = {"anio_convenio": "2025", "superficie_estatal": "1", "superficie_conafor": "1,5"}
    validar(datos, Decimal("1.5"))
    with pytest.raises(DatoInvalido, match="del convenio"):
        validar(datos, Decimal("1"))


def test_rhf_no_repite_la_superficie_en_los_conceptos():
    validar = postulacion_de("RHF").validar_datos
    datos = {
        "superficie_total": "275.5937",
        "modalidad_uno": "100",
        "modalidad_dos": "100",
        "bosques_agua": "75.5937",
    }
    validar(datos)
    with pytest.raises(DatoInvalido, match="modalidad uno"):
        validar({**datos, "modalidad_uno": "275.5937", "modalidad_dos": "275.5937", "bosques_agua": "275.5937"})
    with pytest.raises(DatoInvalido, match="no puede ser mayor"):
        validar({**datos, "bosques_agua": "300"})


def test_mfs_conserva_dependencias_y_certificacion():
    datos = datos_tecnicos({"fsc_cadena": "si", "recursos_pmf": "sin marca", "otro_programa_donde": "PS"})
    assert datos == {"fsc_cadena": "si"}
    politica = postulacion_de("MFS")
    assert {d.clave for d in politica.adicionales(datos) if d.obligatorio} == {"oficio_autorizacion", "certificado_fsc"}
    assert politica.variante_501 == "B"
