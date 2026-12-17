"""Resoluciones del Comité: elegibilidad, persistencia, publicación e idempotencia."""

from test_acto_juridico import cabeceras

RUTA = "/interno/v1/resoluciones-comite"


def contexto(*, solicitud=1, programa="CC", resultado="aprobada", sesion="S-1", acuerdo="A-1",
             fecha="2026-12-14", motivo="Fundamento del acuerdo", estado="dictaminada_tecnico",
             juridico="procedente", tecnico="factible"):
    return {"solicitud_id": solicitud, "programa": programa, "resultado": resultado, "sesion": sesion,
            "acuerdo": acuerdo, "fecha": fecha, "motivo": motivo, "estado": estado,
            "juridico": juridico, "tecnico": tecnico}


def emitir(cliente, *, operacion="res-1", datos=None, puesto="comite", version=0):
    return cliente.post(RUTA, json={"contexto": datos or contexto(), "version": version,
                                    "observaciones": "Acta del comité", "emisor": "Comité"},
                        headers={**cabeceras(puesto), "X-Operacion-ID": operacion})


def publicacion(*, renglones=None, tipo="primera", acuerdo="A-1", programa="CC", motivo=""):
    if renglones is None:
        renglones = [{
            "dictamenes": {"referencia": 1, "estado": "dictaminada_tecnico", "juridico": "procedente",
                           "tecnico": "factible"},
            "corte": "beneficiario", "existe": True, "convocatoria_id": 1, "programa": programa,
            "superficie": "1", "tope": "2", "previa": None, "acuerdo_previo": None, "motivo": "",
        }]
    return {"convocatoria_id": 1, "programa": programa, "nombre": "Capturando Carbono", "tipo": tipo,
            "sesion": "S-1", "acuerdo": acuerdo, "fecha": "2026-12-14", "motivo": motivo, "audiencia": False,
            "renglones": renglones}


def test_permisos_y_acto_vigente(cliente):
    assert emitir(cliente, puesto="area_tecnica").status_code == 403
    invalida = emitir(cliente, datos=contexto(resultado="aprobada", tecnico="no_factible"))
    assert invalida.status_code == 409
    sin_motivo = emitir(cliente, datos=contexto(motivo=" "))
    assert sin_motivo.status_code == 422
    respuesta = emitir(cliente)
    assert respuesta.status_code == 200, respuesta.text
    acto = respuesta.json()
    assert acto["version"] == 1 and acto["vigente"] is True and acto["resultado"] == "aprobada"
    repetida = emitir(cliente)
    assert repetida.status_code == 200 and repetida.json() == acto
    incompatible = emitir(cliente, datos=contexto(resultado="no_aprobada"))
    assert incompatible.status_code == 409
    consulta = cliente.get(f"{RUTA}/1", headers=cabeceras("seguimiento"))
    assert consulta.status_code == 200 and consulta.json()["id"] == acto["id"]
    assert cliente.get(f"{RUTA}/1", headers=cabeceras("delegacion")).status_code == 403


def test_nueva_version_desmarca_la_anterior(cliente):
    primera = emitir(cliente).json()
    segunda = emitir(cliente, operacion="res-2", datos=contexto(resultado="no_aprobada", sesion="S-2",
                                                               acuerdo="A-2", motivo="Corrección"))
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["version"] == primera["version"] + 1
    historial = cliente.get(f"{RUTA}/1/historial", headers=cabeceras("comite")).json()
    assert [(acto["resultado"], acto["vigente"]) for acto in historial] == [
        ("aprobada", False), ("no_aprobada", True),
    ]
    assert cliente.get(f"{RUTA}/1", headers=cabeceras("comite")).json()["id"] == segunda.json()["id"]


def test_reversion_y_nueva_resolucion(cliente):
    acto = emitir(cliente).json()
    reversion = cliente.post(
        f"{RUTA}/1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("comite"), "X-Operacion-ID": "rev-res"},
    )
    assert reversion.status_code == 200, reversion.text
    assert reversion.json()["revertido"] is True and reversion.json()["motivo_reversion"] == "Ensayo"
    repetida = cliente.post(
        f"{RUTA}/1/reversion", json={"motivo": "Ensayo"},
        headers={**cabeceras("comite"), "X-Operacion-ID": "rev-res"},
    )
    assert repetida.status_code == 200 and repetida.json() == reversion.json()
    otra = cliente.post(
        f"{RUTA}/1/reversion", json={"motivo": "Otro"},
        headers={**cabeceras("comite"), "X-Operacion-ID": "rev-res"},
    )
    assert otra.status_code == 409
    assert cliente.get(f"{RUTA}/1", headers=cabeceras("comite")).json() is None
    nueva = emitir(cliente, operacion="res-3", datos=contexto(sesion="S-3", acuerdo="A-3"))
    assert nueva.status_code == 200 and nueva.json()["version"] == acto["version"] + 1


def test_publicacion_persiste_lote_y_reintenta(cliente):
    cuerpo = publicacion()
    respuesta = cliente.post(f"{RUTA}/publicacion", json=cuerpo,
                             headers={**cabeceras("comite"), "X-Operacion-ID": "pub-1"})
    assert respuesta.status_code == 200, respuesta.text
    lote = respuesta.json()
    assert len(lote["actos"]) == 1 and lote["actos"][0]["solicitud_id"] == 1
    assert lote["actos"][0]["motivo"].startswith("La lista publicada de Capturando Carbono")
    repetida = cliente.post(f"{RUTA}/publicacion", json=cuerpo,
                            headers={**cabeceras("comite"), "X-Operacion-ID": "pub-1"})
    assert repetida.status_code == 200 and repetida.json() == lote
    incompatible = cliente.post(f"{RUTA}/publicacion", json=publicacion(acuerdo="A-9"),
                                headers={**cabeceras("comite"), "X-Operacion-ID": "pub-1"})
    assert incompatible.status_code == 409
    correccion = publicacion(
        tipo="correccion", acuerdo="A-2", motivo="Se corrige el lugar",
        renglones=[{
            "dictamenes": {"referencia": 1, "estado": "resuelta", "juridico": "procedente",
                           "tecnico": "factible"},
            "corte": "no_factible", "existe": True, "convocatoria_id": 1, "programa": "CC",
            "superficie": "1", "tope": "2", "previa": "aprobada", "acuerdo_previo": "A-1",
            "motivo": "Se corrige el lugar",
        }],
    )
    segunda = cliente.post(f"{RUTA}/publicacion", json=correccion,
                           headers={**cabeceras("comite"), "X-Operacion-ID": "pub-2"})
    assert segunda.status_code == 200, segunda.text
    assert segunda.json()["actos"][0]["version"] == 2
    historial = cliente.get(f"{RUTA}/1/historial", headers=cabeceras("comite")).json()
    assert [acto["vigente"] for acto in historial] == [False, True]


def test_importacion_reconciliacion_y_reversion(cliente):
    registros = [
        {"solicitud_id": 1, "programa": "CC", "resultado": "aprobada", "sesion": "H-1", "acuerdo": "HA-1",
         "fecha": "2026-01-10", "motivo": "Histórico", "observaciones": "", "version": 1, "vigente": True,
         "dictamen_juridico": "procedente", "dictamen_tecnico": "factible", "huella": "rh-1"},
        {"solicitud_id": 2, "programa": "PS", "resultado": "lista_espera", "sesion": "H-2", "acuerdo": "HA-2",
         "fecha": "2026-01-11", "motivo": "Histórico", "observaciones": "", "version": 1, "vigente": True,
         "dictamen_juridico": "procedente", "dictamen_tecnico": "factible", "huella": "rh-2"},
    ]
    cabecera = cabeceras("orquestador", "servicio")
    importar = cliente.post(f"{RUTA}/importar", json={"lote": "resoluciones", "registros": registros},
                            headers=cabecera)
    assert importar.status_code == 200 and importar.json()["importados"] == 2, importar.text
    repetida = cliente.post(f"{RUTA}/importar", json={"lote": "resoluciones", "registros": registros},
                            headers=cabecera)
    assert repetida.json()["existentes"] == 2
    conciliacion = cliente.post(f"{RUTA}/reconciliar", json={"registros": registros}, headers=cabecera)
    assert conciliacion.json()["cuadra"] is True
    nueva = emitir(cliente, operacion="res-nueva", datos=contexto(sesion="S-N", acuerdo="A-N"))
    assert nueva.status_code == 200
    reversion = cliente.post(f"{RUTA}/importar/revertir", json={"lote": "resoluciones"},
                             headers={**cabecera, "X-Operacion-ID": "rev-resoluciones"})
    assert reversion.status_code == 200 and reversion.json()["total"] == 2
    # El acto nuevo posterior a la importación no se revierte.
    assert cliente.get(f"{RUTA}/1", headers=cabeceras("comite")).json()["id"] == nueva.json()["id"]
    posterior = cliente.post(f"{RUTA}/reconciliar", json={"registros": registros}, headers=cabecera)
    assert posterior.json()["cuadra"] is False
    assert cliente.get(f"{RUTA}/2", headers=cabeceras("comite")).json() is None
