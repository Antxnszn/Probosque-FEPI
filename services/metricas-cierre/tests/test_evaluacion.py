from dataclasses import asdict, replace

import pytest
from fastapi.testclient import TestClient

from app.infraestructura.configuracion import settings
from app.general.cierre import Caso, resultado
from app.general.indicadores import Registro
from app.main import app
from app.programas.indicadores import resumen

cliente = TestClient(app)
cabeceras = {"X-Interno": settings.interno_token, "X-Clase": "servicio", "X-Puesto": "expediente-digital"}
ruta = "/interno/v1/indicadores"
base = Registro(0, "CC", "aprobada", ["", "2", "4"], ["10.20", "2.15"], [], {}, [])
caso = Caso(1, "CC", "formalizada", False, True, False, True, True, 1, [1], True)


@pytest.mark.parametrize("campo, valor", [
    ("cerrado", True), ("estado", "archivada"), ("en_periodo", False),
    ("informe_completo", False), ("paquete_listo", False), ("pedidos", 3), ("avisados", []),
])
def test_no_pasa_si_falta_evidencia(campo, valor):
    assert resultado(replace(caso, requiere_segunda=False, **{campo: valor})) == ""


def test_cierre_exige_orden_y_distingue_reintegro():
    assert resultado(caso) == ""
    assert resultado(replace(caso, pedidos=2, avisados=[1, 2])) == "cierre"
    assert resultado(replace(caso, depositado=True, paquete_listo=False)) == "reintegro"
    assert resultado(replace(caso, depositado=True, cerrado=True)) == ""
    r = cliente.post("/interno/v1/cierres", json=[asdict(caso)], headers=cabeceras)
    assert r.json() == [{"referencia": 1, "resultado": ""}]


def test_solo_expediente_y_lotes_sin_duplicados():
    assert cliente.post(ruta, json=[]).status_code == 401
    assert cliente.post(ruta, json=[], headers={**cabeceras, "X-Clase": "personal"}).status_code == 403
    assert cliente.post(ruta, json=[asdict(base)] * 2, headers=cabeceras).status_code == 422
    assert cliente.post(ruta, json=[asdict(replace(base, programa="OTRO"))], headers=cabeceras).status_code == 422
    with pytest.raises(ValueError):
        resumen([replace(base, programa="OTRO")])


def test_indicadores_conservan_orden_dinero_y_lectura_mas_reciente():
    filas = [
        replace(base, inicial={"inventario": [{"especie": "sin ecuación"}]}),
        replace(base, programa="PSA", referencia=1, inicial={"cuenca_alta": "50", "infiltracion": "6", "pendiente": "10"},
                mediciones=[{"lluvia": 20}, {"lluvia": 1}]),
        replace(base, programa="RHF", referencia=2, inicial={"obras_suelo": "7"}, mediciones=[{"plantas_vistas": 1200}]),
        replace(base, programa="PS", referencia=3, inicial={"inventario": [{"especie": "Pino", "plantas": "12"}]}),
        replace(base, programa="MFS", referencia=4, marcas=["etf_uma", "fsc_cadena"]),
        replace(base, resultado="lista_espera", referencia=5),
        replace(base, resultado="no_aprobada", referencia=6),
    ]
    respuesta = cliente.post(ruta, json=list(map(asdict, filas)), headers=cabeceras)
    assert respuesta.status_code == 200, respuesta.text
    cc, psa, rhf, ps, mfs = respuesta.json()
    assert [p["programa"] for p in respuesta.json()] == ["CC", "PSA", "RHF", "PS", "MFS"]
    assert (cc["beneficiario"], cc["lista_espera"], cc["fuera"]) == (1, 1, 1)
    assert cc["padron"] == [{"referencia": 0, "monto": "$12.35", "hectareas": "2 ha"}]
    assert cc["disponibles"][1]["valor"] == "Sin ecuación"
    assert psa["disponibles"][1]["valor"] == "60.00 m³"
    assert [i["valor"] for i in rhf["disponibles"]] == ["2 ha", "1,200", "7", "1"]
    assert [i["valor"] for i in ps["disponibles"]] == ["2 ha", "Pino 12", "12"]
    assert [i["valor"] for i in mfs["disponibles"]] == ["2 ha", "1", "1"]


def test_muestreo_de_carbono_y_ausencia_de_medicion():
    datos = {"especie": "Encino", "arboles_ha": "100", "diametro": "20"}
    tablero = resumen([replace(base, mediciones=[{"inventario": [datos]}])])
    calculo = 0.0841 * 20 ** 2.312 * 200 / 1000 * 0.48 * 3.6667
    assert tablero[0]["disponibles"][1]["valor"] == f"{calculo:.2f} t"
    vacio = resumen([])
    assert vacio[0]["disponibles"][1]["valor"] == "Sin muestreo"
    assert vacio[1]["disponibles"][1]["valor"] == "Sin lectura"
