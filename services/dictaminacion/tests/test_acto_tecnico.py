"""Acto técnico: invariantes trasladados, persistencia, idempotencia y reversión."""

import pytest

from app.general.acto_juridico import Conflicto
from app.general.acto_tecnico import Contexto, Entrada, validar
from app.programas.dictamen import dictamen_de

from test_acto_juridico import cabeceras



def contexto(*, programa="CC", estado="dictaminada_juridico", juridico="procedente", version=0,
             declarada="10", comprobada="9", dictamen=""):
    return Contexto(
        solicitud_id=1, programa=programa, estado=estado, juridico=juridico, version=version,
        dictamen=dictamen, declarada=None if declarada is None else __import__("decimal").Decimal(declarada),
        comprobada=None if comprobada is None else __import__("decimal").Decimal(comprobada),
    )


def entrada(**cambios):
    datos = {
        "marca": "factible", "superficie": "9", "justificacion": "", "fundamentacion": "Fundamento",
        "excepciones": "", "arbolada": "", "anp_federal": "", "aprovechamiento": "", "sobreposicion": "",
        "puntuacion": "", "conceptos": "", "emisor": "Área técnica",
    }
    datos.update(cambios)
    return Entrada(**datos)


def fotografia(**cambios):
    datos = {
        "solicitud_id": 1, "programa": "CC", "estado": "dictaminada_juridico", "juridico": "procedente",
        "version": 0, "dictamen": "", "declarada": "10", "comprobada": "9", "validacion_superficie": {},
    }
    datos.update(cambios)
    return datos


def comando(**cambios):
    datos = {
        "marca": "factible", "superficie_factible": "9", "justificacion_superficie": "",
        "fundamentacion": "Fundamento", "excepciones": "", "superficie_arbolada": "",
        "anp_federal": "", "aprovechamiento_permitido": "", "sobreposicion_gabinete": "",
        "puntuacion": "", "conceptos": "", "emisor": "Área técnica",
    }
    datos.update(cambios)
    return datos


def emitir(cliente, *, operacion="top-1", contexto_datos=None, datos=None, puesto="area_tecnica"):
    return cliente.post(
        "/interno/v1/dictamenes-tecnicos",
        json={"contexto": contexto_datos or fotografia(), **(datos or comando())},
        headers={**cabeceras(puesto), "X-Operacion-ID": operacion},
    )


def test_invariantes_de_superficie_y_procedencia():
    politica = dictamen_de("CC")
    with pytest.raises(Conflicto, match="dictamen jurídico procedente"):
        validar(contexto(estado="recibida", juridico=""), entrada(), politica)
    with pytest.raises(Conflicto, match="dictamen jurídico procedente"):
        validar(contexto(juridico="no_procedente"), entrada(), politica)
    with pytest.raises(ValueError, match="no puede superar la solicitada"):
        validar(contexto(), entrada(superficie="11"), politica)
    with pytest.raises(ValueError, match="comprobada"):
        validar(contexto(), entrada(superficie="10"), politica)
    with pytest.raises(ValueError, match="Justifica"):
        validar(contexto(), entrada(superficie="8"), politica)
    assert validar(contexto(), entrada(superficie="8", justificacion="Zona excluida"), politica).superficie == "8"
    with pytest.raises(ValueError, match="Registra la superficie"):
        validar(contexto(), entrada(superficie=""), politica)
    for valor in ("-1", "NaN", "Infinity", "texto"):
        with pytest.raises(ValueError, match="finito no negativo"):
            validar(contexto(), entrada(superficie=valor), politica)


@pytest.mark.parametrize("programa", ["PSA", "MFS"])
def test_puntuacion_de_gabinete(programa):
    politica = dictamen_de(programa)
    for valor in ("101", "-1", "1.5"):
        with pytest.raises(ValueError, match="puntuación"):
            validar(contexto(programa=programa), entrada(puntuacion=valor), politica)
    assert validar(contexto(programa=programa), entrada(puntuacion="35"), politica).gabinete["puntuacion"] == 35


def test_rhf_exige_concepto_factible():
    with pytest.raises(ValueError):
        validar(contexto(programa="RHF"), entrada(conceptos="{}"), dictamen_de("RHF"))
    assert validar(contexto(programa="RHF"), entrada(conceptos='{"modalidad_dos":"factible"}'),
                   dictamen_de("RHF")).marca == "factible"


def test_permisos_emision_idempotente_documento_y_reversion(cliente):
    assert cliente.post("/interno/v1/dictamenes-tecnicos", json={}).status_code == 401
    assert emitir(cliente, puesto="unidad_juridica").status_code == 403
    primera = emitir(cliente)
    assert primera.status_code == 200, primera.text
    acto = primera.json()
    assert acto["marca"] == "factible" and acto["version"] == 1 and acto["documento_estado"] == "pendiente"
    repetida = emitir(cliente)
    assert repetida.status_code == 200 and repetida.json() == acto
    assert emitir(cliente, operacion="top-2").status_code == 409
    documento = cliente.post(
        "/interno/v1/dictamenes-tecnicos/1/documento",
        json={"documento_id": 88, "ruta": "dictamen-tecnico.pdf", "huella": "b" * 64},
        headers={**cabeceras("orquestador", "servicio"), "X-Operacion-ID": "doc-tecnico"},
    )
    assert documento.status_code == 200, documento.text
    assert documento.json()["documento_estado"] == "confirmado" and documento.json()["documento_id"] == 88
    reversion = cliente.post(
        "/interno/v1/dictamenes-tecnicos/1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("area_tecnica"), "X-Operacion-ID": "rev-tecnico"},
    )
    assert reversion.status_code == 200, reversion.text
    assert reversion.json()["revertido"] is True and reversion.json()["version"] == 2
    nueva = emitir(cliente, operacion="top-3", contexto_datos=fotografia(version=2))
    assert nueva.status_code == 200, nueva.text
    assert nueva.json()["version"] == 3


def test_importacion_reconciliacion_y_reversion(cliente):
    registros = [
        {"solicitud_id": 1, "programa": "CC", "marca": "factible", "huella": "h-1"},
        {"solicitud_id": 2, "programa": "PSA", "marca": "no_factible", "huella": "h-2"},
    ]
    importar = cliente.post(
        "/interno/v1/dictamenes-tecnicos/importar", json={"lote": "tecnico", "registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert importar.status_code == 200 and importar.json()["importados"] == 2, importar.text
    repetida = cliente.post(
        "/interno/v1/dictamenes-tecnicos/importar", json={"lote": "tecnico", "registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert repetida.json()["existentes"] == 2
    conciliacion = cliente.post(
        "/interno/v1/dictamenes-tecnicos/reconciliar", json={"registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert conciliacion.status_code == 200 and conciliacion.json()["cuadra"] is True
    reversion = cliente.post(
        "/interno/v1/dictamenes-tecnicos/importar/revertir", json={"lote": "tecnico"},
        headers={**cabeceras("orquestador", "servicio"), "X-Operacion-ID": "rev-lote-tecnico"},
    )
    assert reversion.status_code == 200 and sorted(reversion.json()["revertidos"]) == [1, 2]
    posterior = cliente.post(
        "/interno/v1/dictamenes-tecnicos/reconciliar", json={"registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert posterior.json()["cuadra"] is False
