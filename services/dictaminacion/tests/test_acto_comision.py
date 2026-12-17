"""Comisión de Verificación Técnica del FIPASAHEM: integración, aval, persistencia y reversión."""

from test_acto_juridico import cabeceras

RUTA = "/interno/v1/comisiones-psahem"


def contexto(**cambios):
    datos = {
        "solicitud_id": 1,
        "programa": "PSA",
        "visita": "V-1",
        "acuerdo": "CA-1",
        "fecha": "2026-12-14",
        "puntaje": 85,
        "aval": True,
        "integrantes": [
            {"asiento": "probosque_1", "nombre": "Ana Pérez"},
            {"asiento": "probosque_2", "nombre": "Luis Gómez"},
            {"asiento": "conafor", "nombre": "María Ruiz"},
            {"asiento": "caem", "nombre": "Jorge Díaz"},
        ],
        "anexo": {"superficie_verificada": "10.5", "cobertura": "bosque"},
        "observaciones": "",
        "irregularidades": [],
        "referencia_documental": "FO-PB-000",
        "emisor": "Dirección de Restauración y Fomento Forestal",
        "estado": "dictaminada_tecnico",
        "juridico": "procedente",
        "tecnico": "factible",
        "puntaje_tecnico": 85,
    }
    datos.update(cambios)
    return datos


def emitir(cliente, *, datos=None, operacion="com-1", puesto="area_tecnica", version=0):
    return cliente.post(
        f"{RUTA}/verificaciones",
        json={"contexto": datos or contexto(), "version": version},
        headers={**cabeceras(puesto), "X-Operacion-ID": operacion},
    )


def test_integracion_normativa(cliente):
    respuesta = cliente.get(f"{RUTA}/integracion", headers=cabeceras("comite"))
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert [asiento["id"] for asiento in cuerpo["asientos"]] == [
        "probosque_1", "probosque_2", "conafor", "caem",
    ]
    assert [asiento["nombre"] for asiento in cuerpo["asientos"]] == [
        "PROBOSQUE", "PROBOSQUE", "CONAFOR", "CAEM",
    ]
    assert "31 a 34" in cuerpo["fundamento"]
    assert "no fija quórum" in cuerpo["nota"]
    assert cliente.get(f"{RUTA}/integracion", headers=cabeceras("delegacion")).status_code == 403


def test_permisos_y_validaciones(cliente):
    assert emitir(cliente, puesto="comite").status_code == 403
    assert emitir(cliente, datos=contexto(juridico="no_procedente")).status_code == 422
    assert emitir(cliente, datos=contexto(tecnico="no_factible")).status_code == 422
    assert emitir(cliente, datos=contexto(aval=False)).status_code == 422
    assert emitir(cliente, datos=contexto(aval=False, observaciones="No se pudo recorrer")).status_code == 200
    assert emitir(cliente, datos=contexto(puntaje=120)).status_code == 422
    assert emitir(cliente, datos=contexto(
        integrantes=[{"asiento": "inventado", "nombre": "Alguien"}],
    )).status_code == 422
    assert emitir(cliente, datos=contexto(
        integrantes=[{"asiento": "conafor", "nombre": "Uno"}, {"asiento": "conafor", "nombre": "Dos"}],
    )).status_code == 422
    assert emitir(cliente, datos=contexto(
        integrantes=[{"asiento": "conafor", "nombre": "Uno"}, {"asiento": "caem", "nombre": "Uno"}],
    )).status_code == 422
    assert emitir(cliente, datos=contexto(puntaje=70)).status_code == 422


def test_acto_idempotente_y_versionado(cliente):
    respuesta = emitir(cliente)
    assert respuesta.status_code == 200, respuesta.text
    acto = respuesta.json()
    assert acto["version"] == 1 and acto["vigente"] is True and acto["aval"] is True
    assert acto["integrantes"][0] == {"asiento": "probosque_1", "nombre": "Ana Pérez"}
    repetida = emitir(cliente)
    assert repetida.status_code == 200 and repetida.json() == acto
    incompatible = emitir(cliente, datos=contexto(visita="V-9"))
    assert incompatible.status_code == 409
    consulta = cliente.get(f"{RUTA}/verificaciones/1", headers=cabeceras("seguimiento"))
    assert consulta.status_code == 200 and consulta.json()["id"] == acto["id"]
    assert cliente.get(f"{RUTA}/verificaciones/1", headers=cabeceras("delegacion")).status_code == 403


def test_irregularidades_y_nueva_version(cliente):
    primera = emitir(cliente, datos=contexto(
        irregularidades=[{"descripcion": "El polígono no coincide", "fundamento": "Anexo Técnico"}],
        aval=False, observaciones="Se informa al Comité Técnico",
    ))
    assert primera.status_code == 200, primera.text
    assert primera.json()["irregularidades"][0]["descripcion"] == "El polígono no coincide"
    segunda = emitir(cliente, operacion="com-2", datos=contexto(visita="V-2", acuerdo="CA-2", puntaje=90, puntaje_tecnico=90),
                     version=1)
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["version"] == 2
    historial = cliente.get(f"{RUTA}/verificaciones/1/historial", headers=cabeceras("comite")).json()
    assert [(acto["visita"], acto["vigente"]) for acto in historial] == [("V-1", False), ("V-2", True)]


def test_reversion(cliente):
    acto = emitir(cliente).json()
    reversion = cliente.post(
        f"{RUTA}/verificaciones/1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("area_tecnica"), "X-Operacion-ID": "rev-com"},
    )
    assert reversion.status_code == 200, reversion.text
    assert reversion.json()["revertido"] is True
    repetida = cliente.post(
        f"{RUTA}/verificaciones/1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("area_tecnica"), "X-Operacion-ID": "rev-com"},
    )
    assert repetida.status_code == 200 and repetida.json() == reversion.json()
    assert cliente.get(f"{RUTA}/verificaciones/1", headers=cabeceras("comite")).json() is None
    nueva = emitir(cliente, operacion="com-3", datos=contexto(visita="V-3", acuerdo="CA-3"))
    assert nueva.status_code == 200 and nueva.json()["version"] == acto["version"] + 1
