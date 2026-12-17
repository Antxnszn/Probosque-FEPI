from dataclasses import asdict, replace

import pytest
from app.infraestructura.configuracion import settings
from app.general.listas import Par
from app.general.priorizacion import Candidatura
from app.general.propuestas import Propuesta, proponer
from app.main import app
from app.programas.comite import COMITE
from app.programas.priorizacion import PREFERENCIA, preferencia_de
from fastapi.testclient import TestClient

base = Candidatura(
    Par(1, "recibida", "procedente", "factible"),
    "CC",
    "2026-03-01T10:00:00",
    "",
    False,
    None,
    {},
    {},
    20,
    10,
    "Cuota.",
    "N/A",
)


def persona(id, **datos):
    return replace(base, dictamenes=replace(base.dictamenes, referencia=id), **datos)


def peticion(filas, saldo=10):
    return Propuesta(dict.fromkeys(PREFERENCIA, saldo), filas)


def orden(filas, programa="CC", saldo=10):
    return proponer(peticion(filas, saldo), PREFERENCIA, COMITE)[programa]["ordenadas"]


@pytest.mark.parametrize("programa, minimo", [("CC", 1), ("PSA", 20), ("PS", 0.5)])
def test_debajo_del_minimo_no_interrumpe_el_recorrido(programa, minimo):
    lista = orden(
        [
            persona(2, programa=programa, hectareas=minimo),
            persona(1, programa=programa, hectareas=minimo - 0.01),
        ],
        programa,
    )
    assert [f["corte"] for f in lista] == ["espera", "beneficiario"]
    assert lista[0]["monto"] == 0 and "mínimo" in lista[0]["detalle"]


def test_faltante_no_corta_saldo_insuficiente_si():
    lista = orden(
        [
            persona(1, monto=None),
            persona(2, monto=8),
            persona(3, monto=3),
            persona(4, monto=1),
            persona(5, monto=None),
            persona(6, hectareas=0),
        ]
    )
    assert [f["corte"] for f in lista] == [
        "sin_cuota",
        "beneficiario",
        "espera",
        "espera",
        "espera",
        "espera",
    ]
    assert lista[3]["motivo_espera"] == lista[2]["motivo_espera"]
    assert lista[5]["monto"] == 0


@pytest.mark.parametrize(
    "programa,a,b",
    [
        ("CC", {"cantidades": {"reforestacion": 1}}, {"cantidades": {"maderable": 1}, "grupo": "cuidadoras"}),
        ("PSA", {"puntuacion": 75}, {"puntuacion": 74, "visita": {"clase_agua": "permanente"}}),
        (
            "PSA",
            {"puntuacion": 0, "visita": {"clase_agua": "corriente"}},
            {"puntuacion": 0, "tiene_certificado": True},
        ),
        ("RHF", {"fecha": "2026-03-01T23:59"}, {"fecha": "2026-03-02", "visita": {"cobertura_copa": "20"}}),
        (
            "RHF",
            {"fecha": "2026-03-01T23:59", "visita": {"rhf_2024_sobrevivencia": "80"}},
            {"visita": {"sobrevivencia": "79"}},
        ),
        ("PS", {"visita": {"preparacion_terreno": "si"}}, {"grupo": "mujeres_pueblos_indigenas"}),
        ("MFS", {"hectareas": 41}, {"hectareas": 200, "puntuacion": 40}),
        ("MFS", {"hectareas": 42, "puntuacion": 40}, {"hectareas": 41, "puntuacion": 40}),
    ],
)
def test_preferencia_antes_que_identificador(programa, a, b):
    lista = orden([persona(1, programa=programa, **b), persona(2, programa=programa, **a)], programa)
    assert [r["referencia"] for r in lista] == [2, 1]
    assert lista[0]["factores"]
    if programa == "CC":
        assert lista[0]["puntaje"] == 2
    if programa == "PSA":
        assert lista[0]["puntaje"] == a["puntuacion"]


def test_puntos_visita_psa_formacion_dominante_y_empate():
    datos = {
        "psa_formaciones": "tropical,templado",
        "psa_tropical_cobertura": "75",
        "psa_templado_cobertura": "75",
        "cambio_suelo": "si",
        "incendio": "no",
        "tala": "si",
        "plagas": "no",
        "clase_agua": "permanente",
    }
    fila = persona(
        1, programa="PSA", visita=datos, grupo="cuidadoras,mujeres_pueblos_indigenas", tiene_certificado=True
    )
    lugar = preferencia_de("PSA").lugar(fila)
    assert lugar.claves == (44, 1, 1, 1, 2, 6)
    assert lugar.puntaje == 44
    assert "bosque tropical 5" in lugar.texto


def test_no_factibles_conservan_el_orden_y_separan_juridico_de_tecnico():
    filas = [
        replace(base, dictamenes=Par(9, "recibida", "no_procedente", "")),
        replace(base, dictamenes=Par(4, "recibida", "procedente", "no_factible")),
    ]
    datos = proponer(peticion(filas), PREFERENCIA, COMITE)
    assert datos["CC"]["no_factibles"] == [
        {"referencia": 9, "motivo": "Dictamen jurídico no procedente."},
        {"referencia": 4, "motivo": "Dictamen técnico no factible."},
    ]
    assert datos["CC"]["queda"] == 10 and not datos["CC"]["ordenadas"]
    assert datos["CC"]["comite"]["quorum"] == 5
    assert datos["PSA"]["comite"]["obligatorios"] == ["reglamento"]
    assert datos["PS"]["comite"]["quorum"] == 4 and not datos["PS"]["comite"]["audiencia"]
    assert datos["MFS"]["comite"]["audiencia"] and datos["RHF"]["comite"]["audiencia"]


def test_rechaza_saldo_incompleto_programa_ajeno_repeticion_o_estado_invalido():
    with pytest.raises(ValueError):
        preferencia_de("otro")
    for invalida in [
        Propuesta({}, [base]),
        peticion([base], -1),
        peticion([base, base]),
        peticion([replace(base, programa="otro")]),
        peticion([replace(base, dictamenes=replace(base.dictamenes, estado="borrador"))]),
    ]:
        with pytest.raises(ValueError):
            proponer(invalida, PREFERENCIA, COMITE)


def test_contrato_exige_servicio_y_conserva_saldo_por_programa():
    cliente = TestClient(app)
    ruta = "/interno/v1/propuestas"
    cabeceras = {"X-Interno": settings.interno_token, "X-Clase": "servicio", "X-Puesto": "expediente-digital"}
    consulta = asdict(peticion([base]))
    assert cliente.post(ruta, json=consulta).status_code == 401
    assert cliente.post(ruta, json=consulta, headers={**cabeceras, "X-Puesto": "otro"}).status_code == 403
    assert cliente.post(ruta, json={**consulta, "saldos": {}}, headers=cabeceras).status_code == 422
    respuesta = cliente.post(ruta, json=consulta, headers=cabeceras).json()
    assert respuesta["CC"]["queda"] == 0 and respuesta["PS"]["queda"] == 10
    assert respuesta["CC"]["ordenadas"][0]["referencia"] == 1
