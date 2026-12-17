"""Acta de sesión del Comité: quórum, persistencia, idempotencia y reversión."""

from app.programas.comite import comite_de

from test_acto_juridico import cabeceras


def cuerpo(*, programa="CC", sesion="S-1", acuerdo="A-1", fecha="2026-12-14", asientos=None, version=0):
    if asientos is None:
        politica = comite_de(programa)
        asientos = [
            {"id": clave, "presencia": "estuvo", "voto": "aprueba"} for clave, _ in politica.votos
        ] + [
            {"id": clave, "presencia": "estuvo", "voto": ""} for clave, _ in politica.voz
        ]
    return {"programa": programa, "sesion": sesion, "acuerdo": acuerdo, "fecha": fecha,
            "asientos": asientos, "version": version}


def emitir(cliente, *, operacion="ses-1", datos=None, puesto="comite"):
    return cliente.post("/interno/v1/sesiones-comite", json=datos or cuerpo(),
                        headers={**cabeceras(puesto), "X-Operacion-ID": operacion})


def test_permisos_quorum_y_acta(cliente):
    assert emitir(cliente, puesto="area_tecnica").status_code == 403
    sin_quorum = cuerpo(asientos=[{"id": "presidencia", "presencia": "estuvo", "voto": "aprueba"}])
    assert emitir(cliente, datos=sin_quorum).status_code == 422
    respuesta = emitir(cliente)
    assert respuesta.status_code == 200, respuesta.text
    acta = respuesta.json()
    assert acta["evaluacion"]["fecha"] == "14/12/2026" and acta["version"] == 1
    assert acta["evaluacion"]["aprueban"] >= acta["evaluacion"]["minimo"]
    repetida = emitir(cliente)
    assert repetida.status_code == 200 and repetida.json() == acta
    assert emitir(cliente, operacion="ses-2").status_code == 409
    consulta = cliente.get("/interno/v1/sesiones-comite/CC/S-1/A-1", headers=cabeceras("comite"))
    assert consulta.status_code == 200 and consulta.json()["id"] == acta["id"]


def test_reversion_y_nueva_sesion(cliente):
    acta = emitir(cliente).json()
    reversion = cliente.post(
        "/interno/v1/sesiones-comite/CC/S-1/A-1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("comite"), "X-Operacion-ID": "rev-ses"},
    )
    assert reversion.status_code == 200, reversion.text
    assert reversion.json()["revertido"] is True and reversion.json()["version"] == acta["version"] + 1
    repetida = cliente.post(
        "/interno/v1/sesiones-comite/CC/S-1/A-1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("comite"), "X-Operacion-ID": "rev-ses"},
    )
    assert repetida.status_code == 200 and repetida.json() == reversion.json()
    nueva = emitir(cliente, operacion="ses-3", datos=cuerpo(version=2))
    assert nueva.status_code == 200 and nueva.json()["version"] == 3


def test_importacion_reconciliacion_y_reversion(cliente):
    registros = [
        {"programa": "CC", "sesion": "H-1", "acuerdo": "HA-1", "fecha": "2026-01-10",
         "asientos": [{"id": "presidencia", "presencia": "estuvo", "voto": "aprueba"}],
         "evaluacion": {"fecha": "10/01/2026", "votos": [], "voz": []}, "huella": "sh-1"},
        {"programa": "PS", "sesion": "H-2", "acuerdo": "HA-2", "fecha": "2026-01-11",
         "asientos": [], "evaluacion": {"fecha": "11/01/2026", "votos": [], "voz": []}, "huella": "sh-2"},
    ]
    importar = cliente.post("/interno/v1/sesiones-comite/importar", json={"lote": "sesiones", "registros": registros},
                            headers=cabeceras("orquestador", "servicio"))
    assert importar.status_code == 200 and importar.json()["importados"] == 2, importar.text
    repetida = cliente.post("/interno/v1/sesiones-comite/importar", json={"lote": "sesiones", "registros": registros},
                            headers=cabeceras("orquestador", "servicio"))
    assert repetida.json()["existentes"] == 2
    conciliacion = cliente.post("/interno/v1/sesiones-comite/reconciliar", json={"registros": registros},
                                headers=cabeceras("orquestador", "servicio"))
    assert conciliacion.json()["cuadra"] is True
    reversion = cliente.post("/interno/v1/sesiones-comite/importar/revertir", json={"lote": "sesiones"},
                             headers={**cabeceras("orquestador", "servicio"), "X-Operacion-ID": "rev-sesiones"})
    assert reversion.status_code == 200 and reversion.json()["total"] == 2
    posterior = cliente.post("/interno/v1/sesiones-comite/reconciliar", json={"registros": registros},
                             headers=cabeceras("orquestador", "servicio"))
    assert posterior.json()["cuadra"] is False
