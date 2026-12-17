import json
from dataclasses import asdict, replace
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest

from app.infraestructura.configuracion import settings
from app.general.comite import Asiento, Sesion, asistencia
from app.general.dictamen import Conflicto, Revision, Tecnica, juridico, tecnico
from app.general.listas import Par, Publicacion, Renglon, publicar, situacion
from app.main import app
from app.programas.comite import comite_de
from app.programas.dictamen import dictamen_de
from app.programas.psa.dictamen import CLAVES, PERMITIDOS

cliente = TestClient(app)
headers = {"X-Interno": settings.interno_token, "X-Clase": "servicio", "X-Puesto": "expediente-digital"}
base = Tecnica("CC", "dictaminada_juridico", "procedente", "factible", Decimal(9), True,
               Decimal(10), Decimal(9), False, "0", "", None, False, "", "", "")
par = Par(1, "dictaminada_tecnico", "procedente", "factible")
renglon = Renglon(par, "beneficiario", True, 1, "CC", Decimal(9), Decimal(9), None, None, "")
acuerdo = Publicacion(1, "CC", "Capturando Carbono", "primera", "S1", "A1", "2026-03-10", "", False, [renglon])


@pytest.mark.parametrize("clave", ["CC", "PSA", "RHF", "PS", "MFS"])
def test_criterio_y_transiciones_por_programa(clave):
    politica = dictamen_de(clave)
    decision = juridico(Revision(clave, "recibida", " Procedente "), politica)
    assert decision["marca"] == "procedente" and decision["criterio"].startswith("Elegibilidad")
    assert decision["estado"] == "dictaminada_juridico" and decision["error_documento"]
    fila = replace(base, programa=clave)
    if clave == "PSA":
        puntos = {item: min(PERMITIDOS[item]) for item in CLAVES}
        fila = replace(fila, puntuacion=str(sum(puntos.values())), conceptos=json.dumps(puntos))
    dictamen = tecnico(fila, politica)
    assert dictamen["estado"] == "dictaminada_tecnico"
    if clave == "PSA":
        assert dictamen["gabinete"]["puntuacion"] == 50
        assert set(dictamen["gabinete"]["criterios"]) == set(CLAVES)
    else:
        assert dictamen["gabinete"] == ({"puntuacion": 0} if clave == "MFS" else {})
    with pytest.raises(Conflicto):
        tecnico(replace(fila, juridico="no_procedente"), politica)
    with pytest.raises(ValueError, match="comprobada"):
        tecnico(replace(fila, superficie=Decimal(10)), politica)
    with pytest.raises(ValueError, match="Justifica"):
        tecnico(replace(fila, superficie=Decimal(8)), politica)


@pytest.mark.parametrize("clave", ["MFS"])
def test_gabinete_puntuacion_entera(clave):
    politica = dictamen_de(clave)
    for valor in ("", "-1", "101", "1.5"):
        with pytest.raises(ValueError, match="puntuación"):
            tecnico(replace(base, programa=clave, puntuacion=valor), politica)
    assert tecnico(replace(base, programa=clave, puntuacion="100"), politica)["gabinete"]["puntuacion"] == 100


@pytest.mark.parametrize("texto", ["{}", "no es JSON", '{"otro":"factible"}', '{"modalidad_dos":"no_factible"}'])
def test_rhf_factibilidad_de_al_menos_un_concepto(texto):
    with pytest.raises(ValueError):
        tecnico(replace(base, programa="RHF", conceptos=texto), dictamen_de("RHF"))


def test_psa_cuadro_suma_los_puntajes_publicados():
    politica = dictamen_de("PSA")
    puntos = {item: min(PERMITIDOS[item]) for item in CLAVES}
    puntos["cobertura"] = 5
    fila = replace(base, programa="PSA", puntuacion=str(sum(puntos.values())), conceptos=json.dumps(puntos))
    assert tecnico(fila, politica)["gabinete"]["puntuacion"] == sum(puntos.values())
    with pytest.raises(ValueError, match="puntaje publicado"):
        tecnico(replace(fila, conceptos=json.dumps({**puntos, "agua": 9})), politica)
    with pytest.raises(ValueError, match="suma de los criterios"):
        tecnico(replace(fila, puntuacion="100"), politica)
    visita = json.dumps({"coberturas": {"tropical": "30"}, "cuenca_alta": "40", "cuenca_media": "60"})
    with pytest.raises(ValueError, match="debajo del mínimo"):
        tecnico(replace(fila, visita=visita), politica)
    amplia = replace(
        fila, visita=visita, superficie=Decimal("301"), declarada=Decimal("400"),
        comprobada=Decimal("400"), justificada=True, marca="no_factible",
    )
    assert tecnico(amplia, politica)["marca"] == "no_factible"
    with pytest.raises(ValueError, match="tope de la zona"):
        tecnico(replace(amplia, marca="factible"), politica)


def test_rhf_suma_solo_los_conceptos_factibles():
    politica = dictamen_de("RHF")
    cantidades = '{"bosques_agua":"10","modalidad_dos":"20","modalidad_uno":"20","preservacion_2023":"10","preservacion_2024":"10","preservacion_2025":"2"}'
    conceptos = '{"modalidad_uno":"factible","modalidad_dos":"factible","bosques_agua":"factible","preservacion":"no_factible"}'
    fila = replace(base, programa="RHF", conceptos=conceptos, cantidades=cantidades, superficie=Decimal(50), justificada=True)
    assert tecnico(fila, politica)["superficie"] == "50"
    with pytest.raises(ValueError, match="suma de los conceptos factibles"):
        tecnico(replace(fila, superficie=Decimal(72)), politica)


def test_quorum_psa_y_votos_de_plantaciones():
    sesion = Sesion("PSA", "S1", "A1", "2026-03-10", [])
    with pytest.raises(ValueError, match="quórum"):
        asistencia(sesion, comite_de("PSA"))
    con_reglamento = replace(sesion, asientos=[Asiento("reglamento", "estuvo", "")])
    assert asistencia(con_reglamento, comite_de("PSA"))["reglamento"]
    politica = comite_de("PS")
    votos = [Asiento(clave, "estuvo", "aprueba") for clave, _ in politica.votos[:4]]
    with pytest.raises(ValueError, match="aprobaciones"):
        asistencia(replace(sesion, programa="PS", asientos=votos), politica)
    aprobada = replace(sesion, programa="PS", asientos=[*votos, Asiento("contraloria", "estuvo", "")])
    assert asistencia(aprobada, politica)["minimo"] == 4


@pytest.mark.parametrize("programa", ["CC", "PSA", "RHF", "PS", "MFS"])
def test_reasignacion_y_audiencia(programa):
    politica = comite_de(programa)
    cambio = replace(renglon, programa=programa, previa="lista_espera", acuerdo_previo="A0")
    lista = replace(acuerdo, programa=programa, tipo="reasignacion", motivo="Nueva disponibilidad", renglones=[cambio])
    if programa in {"RHF", "MFS"}:
        with pytest.raises(Conflicto, match="audiencia"):
            publicar(lista, politica)
    decisiones = publicar(replace(lista, audiencia=True), politica)
    assert decisiones[0]["resultado"] == "aprobada"
    assert ("fideicomiso" in decisiones[0]["aviso"]) == (programa == "PSA")
    with pytest.raises(Conflicto, match="acuerdo"):
        publicar(replace(lista, audiencia=True, acuerdo="A0"), politica)
    with pytest.raises(Conflicto, match="avanzó"):
        publicar(replace(lista, audiencia=True, renglones=[replace(cambio, dictamenes=replace(par, estado="formalizada"))]), politica)


def test_cambio_sin_sustento_conflicto_y_sin_datos_externos():
    politica = comite_de("CC")
    assert publicar(acuerdo, politica)[0]["referencia"] == 1
    with pytest.raises(ValueError, match="repite"):
        publicar(replace(acuerdo, renglones=[renglon, renglon]), politica)
    with pytest.raises(Conflicto, match="Ya hay"):
        publicar(replace(acuerdo, renglones=[replace(renglon, previa="aprobada")]), politica)
    with pytest.raises(Conflicto, match="no cambia"):
        publicar(replace(acuerdo, tipo="asignacion_posterior", renglones=[replace(renglon, previa="aprobada")]), politica)
    assert situacion(replace(par, juridico="no_procedente"))["permitidos"] == ["no_aprobada"]
    assert not situacion(replace(par, tecnico=""))["listos"]


def test_servicio_exige_credencial_y_valida_asignacion_y_lista():
    ruta = "/interno/v1/asignacion"
    cuerpo = {"dictamenes": asdict(par), "capturada": True, "superficie": "4", "tope": "4"}
    assert cliente.post(ruta, json=cuerpo).status_code == 401
    assert cliente.post(ruta, json=cuerpo, headers={**headers, "X-Clase": "personal"}).status_code == 403
    assert cliente.post(ruta, json=cuerpo, headers=headers).json() == {"referencia": 1, "asignada": "4"}
    assert cliente.post(ruta, json={**cuerpo, "tope": "3"}, headers=headers).status_code == 422
    datos = asdict(replace(acuerdo, renglones=[replace(renglon, superficie=None, tope=None)]))
    respuesta = cliente.post("/interno/v1/publicacion", json=datos, headers=headers)
    assert respuesta.status_code == 200 and respuesta.json()[0]["resultado"] == "aprobada"
    datos["renglones"][0]["existe"] = False
    assert cliente.post("/interno/v1/publicacion", json=datos, headers=headers).status_code == 404
