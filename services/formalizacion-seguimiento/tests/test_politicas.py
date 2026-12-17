from dataclasses import replace
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.infraestructura.configuracion import settings
from app.general.adhesion import ConsultaAdhesion
from app.general.ministraciones import SolicitudPago, plan
from app.general.seguimiento import ResultadoRegistrado, Verificacion, resolver
from app.main import app
from app.programas.adhesion import adhesion_de
from app.programas.ministraciones import pago_de

cliente = TestClient(app)
cabeceras = {"X-Interno": settings.interno_token, "X-Clase": "servicio", "X-Puesto": "expediente-digital"}
base = SolicitudPago(1, "CC", Decimal(10), None, {}, [], False, None, None, False, None, False, True, True)
visita = Verificacion("CC", "proporcional", False, "", "7", Decimal(10), [Decimal("7000.25")])


def calcular(programa, **valores):
    return plan(replace(base, programa=programa, **valores), pago_de(programa))


@pytest.mark.parametrize("ha, importe, porcentaje", [
    ("0.99", "0", 100), ("5", "10000", 100), ("5.01", "10020", 70), ("250", "400000", 70),
])
def test_corte_y_limites_cc(ha, importe, porcentaje):
    p = calcular("CC", hectareas=Decimal(ha))
    assert p["monto"] == Decimal(importe) and p["porcentaje"] == porcentaje
    assert p["requiere_segunda"] == (porcentaje == 70)


@pytest.mark.parametrize("alta, media, certificado, monto", [
    (50, 50, False, None), (51, 99, False, 1400000), (51, 49, True, 1620000),
    (50, 51, True, 510000), (10, 90, False, 450000),
])
def test_psa_cuenca_y_certificado(alta, media, certificado, monto):
    p = calcular("PSA", cuenca_alta=Decimal(alta), cuenca_media=Decimal(media),
                 tiene_certificado=certificado, hectareas=Decimal(500))
    assert p["monto"] == monto
    assert p["porcentaje"] == 70 and "cheque" in p["texto"]


def test_escalar_rhf_y_ps_distingue_mantenimiento():
    rhf = calcular("RHF", cantidades={"modalidad_uno": Decimal(10), "modalidad_dos": Decimal(10)})
    assert rhf["monto"] == 220000
    ps = calcular("PS", cantidades={"comercial": Decimal(7), "maderable": Decimal(3), "mantenimiento_2024": Decimal(1)})
    assert ps["monto"] == 35000
    assert calcular("PS", cantidades={"superficie_navidad": Decimal(3)})["monto"] is None


@pytest.mark.parametrize("marcas, monto, porcentaje", [
    (["etf_uma"], 30000, 70), (["fsc_cadena"], 140000, 50),
    (["etf_dtu", "fsc_cadena"], 315000, None), ([], None, None),
])
def test_mfs_no_inventa_corte_para_conceptos_mixtos(marcas, monto, porcentaje):
    p = calcular("MFS", marcas=marcas)
    assert p["monto"] == monto and p["porcentaje"] == porcentaje


def test_precedencia_de_lista_proporcion_y_redondeo():
    p = calcular("CC", publicado=10001, proporcional=True, acreditada=Decimal(7))
    assert p["inicial"] == Decimal("7000.70")
    assert p["segunda"] == Decimal("0.00") and p["estado_segunda"] == "cubierta"
    assert not p["requiere_segunda"]
    p = calcular("CC", publicado=10001, proporcional=True, acreditada=Decimal(8))
    assert p["segunda"] == Decimal("1000.10") and p["requiere_segunda"]
    assert calcular("CC", incumplimiento=True)["estado_segunda"] == "reintegro"
    assert calcular("CC", primero_avisado=False)["estado_segunda"] == "espera_primero"
    assert calcular("CC", informe_listo=False)["estado_segunda"] == "espera_informe"


def test_adhesion_plazo_modalidad_e_instrumento():
    fila = ConsultaAdhesion(3, "PSA", "1 junio 2026", None, False, "convenio")
    psa = adhesion_de("PSA").evaluar(fila)
    assert psa["titulo"] == "Convenio de concertación" and "septiembre de 2026" in psa["plazo"]
    assert adhesion_de("PSA").evaluar(replace(fila, publicacion=""))["plazo"] == ""
    ps = adhesion_de("PS").evaluar(replace(fila, programa="PS", navidad=True))
    assert ps["titulo"] == "Contrato de adhesión" and "planta" in ps["nota"]
    with pytest.raises(ValueError):
        adhesion_de("PSA").evaluar(replace(fila, instrumento="otro"))
    with pytest.raises(ValueError):
        pago_de("otro")


@pytest.mark.parametrize("superficie", ["-1", "6.999", "10", "NaN", "infinity", "dato"])
def test_superficie_proporcional_invalida(superficie):
    with pytest.raises(ValueError):
        resolver(replace(visita, acreditada=superficie), adhesion_de("CC"))


def test_cierre_de_visita_al_setenta_y_reintegro():
    assert resolver(visita, adhesion_de("CC")) == {"acreditada": 7, "resultado": "proporcional", "reintegro": None}
    con_causa = replace(visita, resultado="incumplimiento", causa="superficie")
    with pytest.raises(ValueError, match="70 %"):
        resolver(con_causa, adhesion_de("CC"))
    parcial = replace(con_causa, acreditada="6.99")
    assert resolver(parcial, adhesion_de("CC"))["reintegro"] == Decimal("7000.25")
    with pytest.raises(ResultadoRegistrado):
        resolver(replace(visita, ya_registrado=True), adhesion_de("CC"))
    with pytest.raises(ValueError, match="avisada"):
        resolver(replace(parcial, avisados=[]), adhesion_de("CC"))
    assert resolver(replace(parcial, programa="RHF", avisados=[]), adhesion_de("RHF"))["reintegro"] == 0


def test_api_valida_emisor_compromisos_y_resultado():
    ruta = "/interno/v1/compromisos"
    assert cliente.post(ruta, json=[]).status_code == 401
    assert cliente.post(ruta, json=[], headers={**cabeceras, "X-Puesto": "otro"}).status_code == 403
    assert cliente.post(ruta, json=[" "], headers=cabeceras).status_code == 422
    assert cliente.post(ruta, json=[" revisar ", " "], headers=cabeceras).json() == ["revisar"]
    assert cliente.post(ruta, json=["x" * 241], headers=cabeceras).status_code == 422
    datos = {"programa": "CC", "resultado": "cumplio", "ya_registrado": True, "causa": "",
             "acreditada": "", "asignada": "1", "avisados": []}
    assert cliente.post("/interno/v1/seguimiento", json=datos, headers=cabeceras).status_code == 409
