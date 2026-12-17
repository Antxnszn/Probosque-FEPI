"""Catálogo postal: formato, existencia y congruencia del domicilio."""

import pytest
from test_validacion_superficie import cabeceras, entorno  # noqa: F401

from app.general.domicilios import MENSAJE_CODIGO_INEXISTENTE, validar_codigo_postal
from app.general.errores import DatoInvalido
from app.infraestructura.catalogos import postal
from app.infraestructura.configuracion import settings

FILAS = """Catálogo de prueba
d_codigo|d_asenta|d_tipo_asenta|D_mnpio|d_estado|d_ciudad|d_CP|c_estado|c_oficina|c_CP|c_tipo_asenta|c_mnpio|id_asenta_cpcons|d_zona|c_cve_ciudad
01000|San Ángel|Colonia|Álvaro Obregón|Ciudad de México|Ciudad de México|01001|09|01001||09|010|0001|Urbano|01
01030|Florida|Colonia|Álvaro Obregón|Ciudad de México|Ciudad de México|01001|09|01001||09|010|0010|Urbano|01
01030|Axotla|Pueblo|Álvaro Obregón|Ciudad de México|Ciudad de México|01001|09|01001||28|010|0009|Urbano|01
50000|Toluca Centro|Colonia|Toluca|México|Toluca|50001|15|50001||09|106|0001|Urbano|01
"""


@pytest.fixture
def catalogo(tmp_path, monkeypatch):
    ruta = tmp_path / "cpdescarga.txt"
    ruta.write_bytes(FILAS.encode("latin-1"))
    monkeypatch.setattr(settings, "catalogo_postal", str(ruta))
    postal.limpiar_cache()
    yield ruta
    postal.limpiar_cache()


def test_consulta_con_ceros_iniciales_y_varias_colonias(entorno, catalogo):  # noqa: F811
    cliente, _ = entorno
    respuesta = cliente.get("/interno/v1/catalogos/codigo-postal/01030", headers=cabeceras(""))
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["codigo_postal"] == "01030"
    assert cuerpo["estado"] == "Ciudad de México"
    assert cuerpo["municipio"] == "Álvaro Obregón"
    assert {item["nombre"] for item in cuerpo["asentamientos"]} == {"Florida", "Axotla"}


def test_codigo_inexistente_o_mal_formado(entorno, catalogo):  # noqa: F811
    cliente, _ = entorno
    inexistente = cliente.get("/interno/v1/catalogos/codigo-postal/99999", headers=cabeceras(""))
    assert inexistente.status_code == 404
    assert inexistente.json()["detail"] == MENSAJE_CODIGO_INEXISTENTE
    assert cliente.get("/interno/v1/catalogos/codigo-postal/123", headers=cabeceras("")).status_code == 422


def test_sin_catalogo_la_consulta_no_esta_disponible(entorno, monkeypatch):  # noqa: F811
    cliente, _ = entorno
    monkeypatch.setattr(settings, "catalogo_postal", "")
    postal.limpiar_cache()
    assert cliente.get("/interno/v1/catalogos/codigo-postal/01000", headers=cabeceras("")).status_code == 503


def test_el_domicilio_debe_ser_congruente(catalogo):
    validar_codigo_postal("01030", "Ciudad de México", "Álvaro Obregón", "Florida", postal.consultar)
    validar_codigo_postal("01000", consulta=postal.consultar)
    with pytest.raises(DatoInvalido, match="entidad"):
        validar_codigo_postal("01030", "México", "Álvaro Obregón", consulta=postal.consultar)
    with pytest.raises(DatoInvalido, match="municipio"):
        validar_codigo_postal("01030", "Ciudad de México", "Toluca", consulta=postal.consultar)
    with pytest.raises(DatoInvalido, match="colonia"):
        validar_codigo_postal("01030", "", "", "Otra", consulta=postal.consultar)


def test_sin_catalogo_solo_se_valida_el_formato():
    validar_codigo_postal("01000")
    with pytest.raises(DatoInvalido, match="5 dígitos"):
        validar_codigo_postal("100")
