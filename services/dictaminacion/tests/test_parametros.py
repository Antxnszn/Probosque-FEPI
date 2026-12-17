"""Comparaciones informativas de visita en los cinco programas."""

from dataclasses import asdict

import pytest
from app.infraestructura.configuracion import settings
from app.general.parametros import Contexto, LimitesPredio
from app.main import app
from app.programas.parametros import parametros_de
from fastapi.testclient import TestClient


def comparar(programa, solicitud, medicion, *, tipo="persona_fisica", certificado=False):
    ctx = Contexto(7, programa, tipo, solicitud, medicion, certificado, LimitesPredio(0.5, 0.25))
    return parametros_de(programa)(ctx)


def test_carbono_por_zona_no_confunde_coberturas_y_admite_captura_anterior():
    datos = {"maderable": "1", "reforestacion": "2"}
    visita = {
        "zona_forestal": "templada",
        "densidad": "60",
        "edad": "4",
        "cobertura_comercial": "0",
        "cobertura_natural": "30",
        "incendio": "no",
        "compensacion_carbono": "si",
    }
    filas = comparar("CC", datos, visita)
    assert [r.tono for r in filas] == ["cumple"] * 5 + ["no_cumple", "cumple", "no_cumple"]
    visita.update(
        tramo_reforestacion_zonas="tropical,semiarida",
        tramo_reforestacion_tropical_densidad="50",
        tramo_reforestacion_tropical_cobertura="19,99",
    )
    filas = comparar("CC", datos, visita)
    assert [r.tono for r in filas[3:9]] == [
        "cumple",
        "no_aplica",
        "cumple",
        "no_aplica",
        "no_aplica",
        "no_aplica",
    ]
    assert filas[3].medido == "50 %" and "tropical" in filas[3].umbral
    assert filas[4].etiqueta == "Sin registrar"


@pytest.mark.parametrize(
    "alta,media,ha,fsc,tono,orden",
    [
        ("50", "50", "500", False, "cumple", "registra"),
        ("50", "50", "19.99", False, "no_cumple", "registra"),
        ("51", "49", "400", False, "cumple", "prioridad"),
        ("51", "49", "401", False, "no_cumple", "prioridad"),
        ("55", "40", "450", True, "cumple", "prioridad"),
        ("55", "45", "450.1", True, "no_cumple", "prioridad"),
        ("20", "80", "301", True, "no_cumple", "prioridad"),
        ("60", "70", "400", False, "cumple", "no_cumple"),
        ("101", "0", "20", False, "cumple", "no_cumple"),
        ("", "", "20", False, "no_aplica", "no_aplica"),
    ],
)
def test_cuenca_dominante_limites_y_datos_incompletos(alta, media, ha, fsc, tono, orden):
    filas = comparar(
        "PSA",
        {"superficie_estatal": ha},
        {
            "cuenca_alta": alta,
            "cuenca_media": media,
            "psa_formaciones": "templado, tropical",
            "psa_templado_cobertura": "49.9",
            "psa_tropical_cobertura": "40",
            "clase_agua": "permanente",
        },
        certificado=fsc,
    )
    assert [r.tono for r in filas[:4]] == ["no_cumple", "cumple", tono, orden]
    assert filas[8].medido == "Río o arroyo permanente" and filas[8].tono == "registra"


def test_psahem_estima_el_volumen_y_no_lo_calcula_si_la_cuenca_pasa_de_100():
    filas = comparar(
        "PSA",
        {"superficie_estatal": "18"},
        {"cuenca_alta": "40", "cuenca_media": "60", "lluvia": "120", "infiltracion": "25", "pendiente": "30", "clase_agua": "ninguno"},
    )
    volumen = filas[-1]
    assert volumen.parametro == "Volumen potencial infiltrado"
    assert volumen.medido == "1,800 m³" and volumen.tono == "registra"
    assert "7.2 ha" in volumen.umbral and "25 mm" in volumen.umbral
    fuera = comparar("PSA", {"superficie_estatal": "18"}, {"cuenca_alta": "60", "cuenca_media": "50", "lluvia": "120", "infiltracion": "25", "pendiente": "30"})
    assert fuera[-1].etiqueta == "Sin cálculo"


def test_preservacion_conserva_orden_y_limites_por_zona():
    solicitud = {
        "superficie_total": "0.5",
        "preservacion_2024": "1",
        "preservacion_2025": "1",
        "modalidad_dos": "2",
    }
    visita = {
        "cobertura_copa": "49",
        "poligono_10": "0.249",
        "poligono_2": "0.25",
        "tipo_vegetacion": " Pino ",
        "rhf_2024_zona": "templada",
        "rhf_2025_zona": "calida",
        "rhf_2024_sobrevivencia": "69.9",
        "rhf_2025_sobrevivencia": "40",
    }
    filas = comparar("RHF", solicitud, visita)
    assert [r.tono for r in filas] == [
        "cumple",
        "no_aplica",
        "cumple",
        "cumple",
        "no_cumple",
        "registra",
        "no_aplica",
        "no_cumple",
        "cumple",
        "no_aplica",
        "registra",
        "no_aplica",
        "no_aplica",
    ]
    assert filas[5].medido == "Pino" and "2024" in filas[7].parametro
    assert filas[10].medido == "250 a 400 plantas"
    assert "Gaceta" in filas[11].umbral
    with pytest.raises(ValueError, match="límites"):
        parametros_de("RHF")(Contexto(7, "RHF", "", {}, visita, False))


def test_planta_de_restauracion_suma_el_rango_templado_y_no_inventa_la_zona_calida():
    templada = comparar(
        "RHF",
        {"modalidad_dos": "2.5", "preservacion_2024": "1.5", "modalidad_uno": "0", "bosques_agua": "0"},
        {"cobertura_copa": "38", "zona_climatica": "templada", "rhf_2024_zona": "templada"},
    )
    plantas = [fila for fila in templada if fila.parametro.startswith("Planta")]
    assert [fila.medido for fila in plantas] == ["625 a 1,000 plantas", "375 a 600 plantas", "1,000 a 1,600 plantas"]
    calida = comparar(
        "RHF",
        {"bosques_agua": "1"},
        {"cobertura_copa": "20", "zona_climatica": "calida"},
    )
    fila = next(item for item in calida if item.parametro.startswith("Planta"))
    assert fila.etiqueta == "Sin rango publicado" and "Gaceta" in fila.umbral


@pytest.mark.parametrize(
    "tipo,tono",
    [("persona_fisica", "no_cumple"), ("nucleo_agrario", "no_aplica"), ("persona_juridica", "no_aplica")],
)
def test_plantacion_y_exenciones(tipo, tono):
    filas = comparar(
        "PS",
        {"maderable": "1", "mantenimiento_2023": "0.5", "superficie_navidad": "1"},
        {
            "numero_poligonos": "3",
            "area_natural": "si",
            "pinus_patula": "si",
            "sobrevivencia": "50",
            "comercializacion": "no",
            "siniestro": "si",
            "especies": "Pinus ayacahuite",
        },
        tipo=tipo,
    )
    assert filas[1].tono == tono and filas[3].tono == "no_cumple"
    assert filas[5].tono == filas[7].tono == "cumple"
    assert filas[-1].etiqueta == "Preferente"
    assert comparar("PS", {}, {})[0].tono == "no_aplica"


def test_manejo_no_infiere_permiso_ni_certificado():
    visita = {"superficie_arbolada": "0", "anp_federal": "si", "sobreposicion": "no"}
    assert [r.tono for r in comparar("MFS", {}, visita)] == ["no_cumple", "no_aplica", "cumple", "no_aplica"]
    visita["aprovechamiento_permitido"] = "no"
    assert [r.tono for r in comparar("MFS", {}, visita, certificado=True)] == [
        "no_cumple",
        "no_cumple",
        "cumple",
        "registra",
    ]


def test_contrato_interno_y_seleccion_estricta():
    cliente = TestClient(app)
    ruta = "/interno/v1/parametros"
    datos = asdict(Contexto(3, "CC", "", {}, {}, False))
    auth = {"X-Interno": settings.interno_token, "X-Clase": "servicio", "X-Puesto": "expediente-digital"}
    assert cliente.post(ruta, json=datos).status_code == 401
    assert cliente.post(ruta, json=datos, headers={**auth, "X-Clase": "personal"}).status_code == 403
    respuesta = cliente.post(ruta, json=datos, headers=auth)
    assert respuesta.status_code == 200 and respuesta.json() == {
        "referencia": 3,
        "programa": "CC",
        "filas": [asdict(i) for i in comparar("CC", {}, {})],
    }
    datos["programa"] = "otro"
    assert cliente.post(ruta, json=datos, headers=auth).status_code == 422
    with pytest.raises(ValueError, match="cinco"):
        parametros_de("otro")
