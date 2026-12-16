"""Validación MIG-01 del dictamen jurídico en el proyecto aislado.

Crea expedientes sintéticos nuevos para los cinco programas y comprueba:
propiedad de escritura, permisos, procedente/no procedente, proyección y
custodia del FO-PB-505, idempotencia, concurrencia, reversión, migración,
reconciliación y regresión de los cinco programas.

Requiere el Compose aislado con las cinco convocatorias DEMO abiertas y las
cuentas ficticias de seed_demo. No escribe SQL y no usa datos personales reales.
"""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

from recorrido_aislado import CASOS, JURIDICAS, contexto
from seed_demo import PASSWORD, llamada, login

BASE = "http://orquestador:8010/api/tramite/v1"
EXPEDIENTE = "http://expediente-digital:8012"
DICTAMINACION = "http://dictaminacion:8013"
INTERNO = os.environ.get("INTERNO_TOKEN", "fepi_interno_dev")
CLIENTE = httpx.Client(timeout=60)
EJECUCION = time.strftime("%Y%m%d%H%M%S")


def cabeceras(puesto="unidad_juridica", clase="personal", usuario="7"):
    return {"X-Interno": INTERNO, "X-Clase": clase, "X-Puesto": puesto,
            "X-Usuario-Id": usuario, "X-Delegacion": ""}


SERVICIO = cabeceras("orquestador", "servicio", "0")


def interno(metodo, url, **kwargs):
    respuesta = CLIENTE.request(metodo, url, **kwargs)
    if respuesta.status_code >= 400:
        raise RuntimeError(f"{metodo} {url}: {respuesta.status_code} {respuesta.text[:300]}")
    return respuesta.json()


def crear_cuenta(programa):
    correo = f"mig01-{programa.lower()}-{EJECUCION}@example.test"
    respuesta = CLIENTE.post(f"{BASE}/cuentas/solicitante", json={
        "nombre": f"Titular sintético {programa}", "correo": correo, "password": PASSWORD,
    })
    if respuesta.status_code not in (200, 409):
        raise RuntimeError(f"Alta de cuenta: {respuesta.status_code} {respuesta.text[:200]}")
    return login(correo, "solicitante")["token"]


def crear_expediente(programa, convocatoria, token, delegacion_token, hoy):
    numero, _, campos = CASOS[programa]
    nombre = f"MIG01-{programa}-{EJECUCION}"
    cuerpo = {
        "convocatoria_id": convocatoria, "programa": programa, "tipo": "persona_fisica",
        "municipio": "Toluca", "delegacion": "Toluca", "nombre_predio": nombre, "etiqueta": "propietario",
        "grupo": "ninguno", "datos_tecnicos": {"carta_poder_activa": "no", **campos},
        "declaratoria_sin_litigio": True, "aviso_privacidad": True,
        "personas": [{"papel": "titular", "nombre": f"Titular ficticio {numero}"},
                     {"papel": "segunda", "nombre": f"Beneficiario ficticio {numero}"}],
    }
    fila = llamada("POST", "/solicitudes", token, json=cuerpo)
    ruta = f"/solicitudes/{fila['id']}"
    requisitos = llamada("POST", "/solicitudes/requisitos-documentales", token,
                         json={"solicitud_id": fila["id"], "solicitud": fila})
    for item in requisitos:
        if item["obligatorio"] and not item["cargado"]:
            clase = item["clave"].split(":")[0]
            llamada("POST", ruta + "/archivos", token, data={
                "clase": clase, "nombre": item["nombre"] if clase == "pedido" else clase,
                "persona_id": str(item.get("persona_id") or 0),
            }, files={"archivo": ("ficticio.pdf", b"%PDF-1.4 ficticio", "application/pdf")})
    x = -99.66 + numero * .01
    llamada("POST", ruta + "/poligono", token, json={
        "vertices": [{"lng": x, "lat": 19.29}, {"lng": x + .008, "lat": 19.29}, {"lng": x, "lat": 19.298}],
    })
    fila = llamada("POST", ruta + "/enviar", token)
    marcas = [{"archivo_id": 0, "correcto": True}] + [
        {"archivo_id": d["id"], "correcto": True}
        for d in fila["archivos"] if d["clase"] not in {"acuse", "acuse_recepcion"}
    ]
    fila = llamada("POST", ruta + "/comprobante", delegacion_token,
                   json={"fecha_visita": hoy, "documentos": marcas})
    if fila["estado"] != "recibida":
        raise RuntimeError(f"{programa} no llegó a recibida: {fila['estado']}")
    return fila


def marcas_legales(fila):
    versiones = {
        item.get("archivo_id"): (item.get("borrador") or {}).get("version", 0)
        for item in (fila.get("revision_juridica") or [])
    }
    ids = [d["id"] for d in fila["formatos"]] + [d["id"] for d in fila["archivos"] if d["clase"] in JURIDICAS]
    return [{"archivo_id": n, "correcto": True, "nota": "", "version": versiones.get(n, 0)} for n in ids]


def dictaminar(solicitud_id, token, *, procede="procedente", marcas=None):
    if marcas is None:
        fila = llamada("GET", f"/solicitudes/{solicitud_id}", token)
        marcas = marcas_legales(fila)
    return llamada("POST", f"/solicitudes/{solicitud_id}/dictamen-juridico", token,
                   data={"procede": procede, "documentos": json.dumps(marcas)})


def acto_directo(solicitud_id):
    return interno("GET", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/{solicitud_id}", headers=SERVICIO)


def test_programas(tokens, abiertas, hoy):
    nuevos = {}
    for programa in ("CC", "PSA", "RHF", "PS", "MFS"):
        token = crear_cuenta(programa)
        fila = crear_expediente(programa, abiertas[programa], token, tokens["delegacion01"], hoy)
        juridico = tokens["unidad_juridica"]
        marcas = marcas_legales(fila)
        rechazo = CLIENTE.post(
            f"{BASE}/solicitudes/{fila['id']}/dictamen-juridico",
            headers={"Authorization": f"Bearer {tokens['area_tecnica']}"},
            data={"procede": "procedente", "documentos": json.dumps(marcas)},
        )
        assert rechazo.status_code == 403, (programa, rechazo.status_code, rechazo.text[:200])
        dictaminada = dictaminar(fila["id"], juridico)
        assert dictaminada["estado"] == "dictaminada_juridico" and dictaminada["dictamen_juridico"] == "procedente"
        assert any(d["clase"] == "fo_pb_505" for d in dictaminada["archivos"])
        acto = acto_directo(fila["id"])
        assert acto and acto["marca"] == "procedente" and acto["version"] == 1
        assert acto["documento_estado"] == "confirmado" and acto["documento_id"]
        anterior = CLIENTE.post(
            f"{EXPEDIENTE}/interno/v1/solicitudes/{fila['id']}/dictamen-juridico",
            headers=cabeceras(), data={"procede": "procedente", "documentos": json.dumps(marcas)},
        )
        assert anterior.status_code == 410, anterior.text[:200]
        nuevos[programa] = (fila["id"], token)
        print(f"{programa}: acto en Dictaminación, FO-PB-505 custodiado y escritor anterior en 410", flush=True)
    return nuevos


def test_no_procedente(tokens, abiertas, hoy):
    token = crear_cuenta("PSA")
    fila = crear_expediente("PSA", abiertas["PSA"], token, tokens["delegacion01"], hoy)
    marcas = marcas_legales(fila)
    marcas[0].update(correcto=False, nota="Documento sintético ilegible")
    resultado = dictaminar(fila["id"], tokens["unidad_juridica"], procede="no_procedente", marcas=marcas)
    assert resultado["estado"] == "dictaminada_juridico" and resultado["dictamen_juridico"] == "no_procedente"
    acto = acto_directo(fila["id"])
    assert acto["marca"] == "no_procedente" and acto["revision"][0]["correcto"] is False
    print("PSA: dictamen no procedente persistido con la nota jurídica", flush=True)


def test_idempotencia(tokens, abiertas, hoy):
    token = crear_cuenta("CC")
    fila = crear_expediente("CC", abiertas["CC"], token, tokens["delegacion01"], hoy)
    contexto_acto = interno(
        "GET", f"{EXPEDIENTE}/interno/v1/solicitudes/{fila['id']}/dictamen-juridico/contexto",
        headers=cabeceras("unidad_juridica"),
    )
    cuerpo = {"contexto": contexto_acto, "procede": "procedente",
              "documentos": marcas_legales(fila), "emisor": "Unidad Jurídica"}
    operacion = f"mig01-idem-{EJECUCION}"
    primera = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos", headers={**cabeceras(), "X-Operacion-ID": operacion}, json=cuerpo)
    segunda = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos", headers={**cabeceras(), "X-Operacion-ID": operacion}, json=cuerpo)
    assert primera == segunda and primera["version"] == 1
    proyeccion = {
        "operacion_id": operacion, "version": primera["version"], "marca": primera["marca"],
        "estado": primera["estado"], "revision": primera["revision"],
        "criterio": primera["criterio"], "emisor": primera["emisor"],
    }
    ruta = f"{EXPEDIENTE}/interno/v1/solicitudes/{fila['id']}/dictamen-juridico/proyeccion"
    uno = interno("POST", ruta, headers=SERVICIO, json=proyeccion)
    dos = interno("POST", ruta, headers=SERVICIO, json=proyeccion)
    assert uno["proyeccion"]["documento_id"] == dos["proyeccion"]["documento_id"]
    detalle = llamada("GET", f"/solicitudes/{fila['id']}", tokens["unidad_juridica"])
    assert len([d for d in detalle["archivos"] if d["clase"] == "fo_pb_505"]) == 1
    print("Idempotencia: mismo acto y mismo documento en dos envíos", flush=True)


def test_concurrencia(tokens, abiertas, hoy):
    token = crear_cuenta("RHF")
    fila = crear_expediente("RHF", abiertas["RHF"], token, tokens["delegacion01"], hoy)
    marcas = marcas_legales(fila)

    def enviar(_):
        return CLIENTE.post(
            f"{BASE}/solicitudes/{fila['id']}/dictamen-juridico",
            headers={"Authorization": f"Bearer {tokens['unidad_juridica']}"},
            data={"procede": "procedente", "documentos": json.dumps(marcas)},
        )

    with ThreadPoolExecutor(max_workers=2) as grupo:
        respuestas = list(grupo.map(enviar, range(2)))
    estados = sorted(r.status_code for r in respuestas)
    assert 200 in estados and set(estados) <= {200, 409}, [r.text[:150] for r in respuestas]
    detalle = llamada("GET", f"/solicitudes/{fila['id']}", tokens["unidad_juridica"])
    assert len([d for d in detalle["archivos"] if d["clase"] == "fo_pb_505"]) == 1
    assert acto_directo(fila["id"])["version"] == 1
    print(f"Concurrencia: {estados} y un solo acto y documento", flush=True)


def test_reversion(tokens, abiertas, hoy):
    token = crear_cuenta("PS")
    fila = crear_expediente("PS", abiertas["PS"], token, tokens["delegacion01"], hoy)
    dictaminada = dictaminar(fila["id"], tokens["unidad_juridica"])
    acto = acto_directo(fila["id"])
    reversion = interno(
        "POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/{fila['id']}/reversion",
        headers={**cabeceras(), "X-Operacion-ID": f"mig01-rev-{EJECUCION}"},
        json={"motivo": "Ensayo de reversión"},
    )
    assert reversion["revertido"] is True and reversion["version"] == acto["version"] + 1
    vuelta = interno(
        "POST", f"{EXPEDIENTE}/interno/v1/solicitudes/{fila['id']}/dictamen-juridico/reversion",
        headers=cabeceras(), json={"operacion_id": f"mig01-rev-proy-{EJECUCION}",
                                   "version": reversion["version"], "motivo": "Ensayo de reversión"},
    )
    solicitud = vuelta["solicitud"]
    assert solicitud["estado"] == "recibida" and solicitud["dictamen_juridico"] == ""
    assert not [d for d in solicitud["archivos"] if d["clase"] == "fo_pb_505"]
    nueva = dictaminar(fila["id"], tokens["unidad_juridica"])
    assert nueva["estado"] == "dictaminada_juridico" and nueva["dictamen_juridico"] == "procedente"
    assert acto_directo(fila["id"])["version"] == reversion["version"] + 1
    print("Reversión: estado, marca y documento restaurados; nuevo dictamen posterior", flush=True)


def test_migracion(nuevos):
    origen = interno("GET", f"{EXPEDIENTE}/interno/v1/dictamenes-juridicos/exportar", headers=SERVICIO)
    existentes = {r["solicitud_id"] for r in interno("GET", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/exportar", headers=SERVICIO)["registros"]}
    registros = [r for r in origen["registros"] if r["solicitud_id"] not in existentes]
    if not registros:
        print("Migración: sin históricos nuevos que ensayar", flush=True)
        return
    ensayo = f"e-{EJECUCION}"
    importado = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/importar", headers=SERVICIO,
                        json={"lote": ensayo, "registros": registros})
    assert not importado["conflictos"], importado
    conciliado = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/reconciliar", headers=SERVICIO,
                         json={"registros": registros})
    assert conciliado["cuadra"], conciliado
    revertido = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/importar/revertir", headers={**SERVICIO, "X-Operacion-ID": f"rev-{ensayo}"},
                        json={"lote": ensayo})
    assert revertido["total"] == len(registros)
    posterior = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/reconciliar", headers=SERVICIO,
                        json={"registros": registros})
    assert posterior["cuadra"] is False and posterior["diferencias"]
    final = f"m-{EJECUCION}"
    interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/importar", headers=SERVICIO,
            json={"lote": final, "registros": registros})
    definitivo = interno("POST", f"{DICTAMINACION}/interno/v1/dictamenes-juridicos/reconciliar", headers=SERVICIO,
                         json={"registros": registros})
    assert definitivo["cuadra"], definitivo
    print(f"Migración: {len(registros)} actos exportados, importados, reconciliados, revertidos y reimportados", flush=True)


def ejecutar():
    if os.environ.get("FEPI_DEMO_AISLADA") != "probosque-demo-aislado":
        raise RuntimeError("Solo se ejecuta en el entorno de demostración aislado")
    tokens, abiertas, hoy = contexto()
    date.fromisoformat(hoy)
    nuevos = test_programas(tokens, abiertas, hoy)
    test_no_procedente(tokens, abiertas, hoy)
    test_idempotencia(tokens, abiertas, hoy)
    test_concurrencia(tokens, abiertas, hoy)
    test_reversion(tokens, abiertas, hoy)
    test_migracion(nuevos)
    print("MIG-01 validado en el entorno aislado", flush=True)


if __name__ == "__main__":
    ejecutar()
