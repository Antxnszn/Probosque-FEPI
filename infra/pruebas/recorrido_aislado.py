"""Pruebas HTTP para el proyecto desechable del Compose de demo.

Requiere las cinco convocatorias DEMO abiertas y las cuentas ficticias de seed_demo.
El proceso no escribe SQL. Actúa exclusivamente a través del Orquestador.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from datetime import date
from decimal import Decimal

import httpx

from seed_demo import PROGRAMAS, archivo, cliente, llamada, login

RUTA_LIBRO = "/finanzas/presupuesto"
RUTA_PROPUESTA = "/listas/propuesta"
MARCA = "Prueba aislada de concurrencia FEPI"
PUESTOS = ("administracion_finanzas", "area_tecnica", "comite", "unidad_juridica", "delegacion01", "uippe", "seguimiento", "fiduciaria")


def autenticacion(token):
    return {"Authorization": f"Bearer {token}"}


def contexto():
    if os.environ.get("FEPI_DEMO_AISLADA") != "probosque-demo-aislado":
        raise RuntimeError("Solo se ejecuta en el entorno de demostración aislado")
    tokens = {puesto: login(f"{puesto}@example.test", "personal")["token"] for puesto in PUESTOS}
    convocatorias = llamada("GET", "/convocatorias", tokens["area_tecnica"])
    abiertas = {}
    for i, programa in enumerate(PROGRAMAS, 1):
        fila = next(c for c in convocatorias if c["titulo"] == f"DEMO {i:02d} {programa}")
        assert fila["lectura"] == "Recepción abierta" and fila["estado"] == "publicada"
        assert [p["clave"] for p in fila["programas"]] == [programa] and fila["anexos"]
        abiertas[programa] = fila["id"]
    if len(convocatorias) != len(abiertas):
        raise RuntimeError("Las convocatorias no corresponden al proyecto de prueba")
    hoy = llamada("GET", "/fecha-operacion")["valor"]
    date.fromisoformat(hoy)
    return tokens, abiertas, hoy


def acceso(tokens):
    assert cliente.get(RUTA_PROPUESTA).status_code == 401
    for rol in ("administracion_finanzas", "unidad_juridica", "delegacion01"):
        assert cliente.get(RUTA_PROPUESTA, headers=autenticacion(tokens[rol])).status_code == 403
    for host, puerto, ruta in [
        ("dictaminacion", 8013, "propuestas"),
        ("formalizacion-seguimiento", 8014, "cotizaciones"),
        ("metricas-cierre", 8015, "indicadores"),
    ]:
        origen = f"http://{host}:{puerto}"
        assert httpx.get(origen + "/health").json()["estado"] == "disponible"
        assert httpx.post(f"{origen}/interno/v1/{ruta}", json=[]).status_code == 401
    print("Autorización pública e interna verificada", flush=True)


def presupuesto(tokens, hoy, probar_concurrencia):
    finanzas = tokens["administracion_finanzas"]
    libro = llamada("GET", RUTA_LIBRO, finanzas)
    if probar_concurrencia:
        if len(libro["movimientos"]) != 1 or any(p["bolsa_registrada"] for p in libro["programas"]):
            raise RuntimeError("La prueba de concurrencia requiere el libro nuevo del proyecto aislado")
        datos = {"programa":"CC", "tipo":"bolsa_asignada", "monto":str(libro["techo"]), "fecha":hoy, "motivo":MARCA}

        def registrar(_):
            return cliente.post(RUTA_LIBRO, headers=autenticacion(finanzas), json=datos)

        with ThreadPoolExecutor(max_workers=2) as grupo:
            respuestas = list(grupo.map(registrar, range(2)))
        assert sorted(r.status_code for r in respuestas) == [201, 409], [r.text[:150] for r in respuestas]
        assert "ya está registrada" in next(r for r in respuestas if r.status_code == 409).json()["detail"]
        libro = llamada("GET", RUTA_LIBRO, finanzas)
        assert len(libro["movimientos"]) == 2 and libro["movimientos"][-1]["origen"] == MARCA
        print("Dos altas concurrentes de CC produjeron 201 y 409 y un solo movimiento", flush=True)
    saldos = {p["programa"]: p["queda"] for p in libro["programas"]}
    assert set(saldos) == set(PROGRAMAS)
    vistas = []
    for puesto in ("comite", "area_tecnica"):
        token = tokens[puesto]
        assert libro == llamada("GET", RUTA_LIBRO, token)
        assert cliente.get(RUTA_LIBRO+"?programa=OTRO", headers=autenticacion(token)).status_code == 422
        vista = llamada("GET", RUTA_PROPUESTA, token)
        assert {p: v["bolsa"] for p,v in vista.items()} == saldos
        vistas.append(vista)
    assert vistas[0] == vistas[1]
    print("Coinciden libro y dos propuestas, incluidas las cinco partidas", flush=True)


# Todos los nombres, mediciones y archivos son de ensayo. No acreditan cumplimiento.
CASOS = {
    "CC": (5, "3", {"superficie_total": "3", "reforestacion": "3"}),
    "PSA": (1, "20", {"superficie_estatal": "20", "anio_convenio": "2025", "superficie_conafor": "1"}),
    "RHF": (2, "4", {"superficie_total":"4", "modalidad_dos":"4"}),
    "PS": (4, "4", {"superficie_total": "4", "maderable": "4"}),
    "MFS": (3, "10", {"etf_maderable":"si"}),
}
JURIDICAS = {"identificacion", "curp", "comprobante", "tenencia", "carta_poder", "acta_eleccion",
             "acta_predio", "acta_constitutiva"}


def solicitar(programa, convocatoria):
    numero, _, campos = CASOS[programa]
    token = login(f"solicitante{numero:02d}@example.test", "solicitante")["token"]
    nombre = f"DEMO-PREDIO-REF-{programa}"
    propias = llamada("GET", "/solicitudes", token)
    if any(f["nombre_predio"] != nombre or f["programa"] != programa or f["convocatoria_id"] != convocatoria for f in propias):
        raise RuntimeError("La cuenta tiene expedientes fuera del escenario aislado")
    assert len(propias) <= 1
    cuerpo = {"convocatoria_id": convocatoria, "programa": programa, "tipo": "persona_fisica",
              "municipio": "Toluca", "delegacion": "Toluca", "nombre_predio": nombre, "etiqueta": "propietario",
              "grupo": "ninguno", "datos_tecnicos": {"carta_poder_activa": "no", **campos},
              "declaratoria_sin_litigio": True, "aviso_privacidad": True,
              "personas": [{"papel":"titular", "nombre":f"Titular ficticio {numero}"},
                           {"papel":"segunda", "nombre":f"Beneficiario ficticio {numero}"}]}
    fila = propias[0] if propias else llamada("POST", "/solicitudes", token, json=cuerpo)
    ruta = f"/solicitudes/{fila['id']}"
    if fila["estado"] == "borrador":
        requisitos = llamada("POST", "/solicitudes/requisitos-documentales", token, json={"solicitud_id":fila["id"], "solicitud":fila})
        for item in requisitos:
            if item["obligatorio"] and not item["cargado"]:
                clase = item["clave"].split(":")[0]
                datos = {"clase": clase, "nombre":item["nombre"] if clase=="pedido" else clase,
                         "persona_id": str(item.get("persona_id") or 0)}
                llamada("POST", ruta+"/archivos", token, data=datos, files={"archivo": archivo()})
        if not fila["tiene_poligono"]:
            x = -99.66 + numero * .01
            vertices = [{"lng": x, "lat": 19.29}, {"lng": x + .008, "lat": 19.29}, {"lng": x, "lat": 19.298}]
            llamada("POST", ruta+"/poligono", token, json={"vertices": vertices})
        fila = llamada("POST", ruta+"/enviar", token)
        assert fila["estado"] == "enviada" and fila["prefolio"]
    assert fila["programa"] == programa and fila["convocatoria_id"] == convocatoria
    assert len(fila["formatos"]) == 2
    for formato in fila["formatos"]:
        assert llamada("GET", ruta + f"/archivos/{formato['id']}", token).startswith(b"%PDF")
    return fila


def dictaminar(programa, convocatoria, tokens, hoy):
    fila = solicitar(programa, convocatoria)
    delegacion = tokens["delegacion01"]
    ruta = f"/solicitudes/{fila['id']}"
    _, ha, _ = CASOS[programa]
    if fila["estado"] == "enviada":
        ids = [0, *(d["id"] for d in fila["archivos"] if d["clase"] not in {"acuse", "acuse_recepcion"})]
        marcas = [{"archivo_id": n, "correcto": True} for n in ids]
        fila = llamada("POST", ruta + "/comprobante", delegacion, json={"fecha_visita": hoy, "documentos": marcas})
        assert fila["estado"] == "recibida" and fila["folio"]
    if fila["estado"] == "recibida":
        fila = llamada("GET", ruta, delegacion)
        informe = fila.get("informe_visita") or {}
        if informe.get("estado") != "finalizado":
            if programa != "MFS":
                llamada("PUT", ruta+"/validacion-superficie", delegacion, json={"comprobada":ha, "observaciones":"Medición de ensayo"})
            datos = {"cuenca_alta":"60", "cuenca_media":"40", "tramos":[{"concepto":"templado", "cobertura":"80"}]} if programa == "PSA" else {}
            informe = {"version":informe.get("version",0), "estado":"finalizado", "tecnico":"Prueba de delegación",
                       "fecha_visita": hoy if programa!="MFS" else None, "datos":datos, "documentos":[]}
            llamada("PUT", ruta+"/informe-visita", delegacion, json=informe)
        juridico = tokens["unidad_juridica"]
        fila = llamada("GET", ruta, juridico)
        ids = [d["id"] for d in fila["formatos"]] + [d["id"] for d in fila["archivos"] if d["clase"] in JURIDICAS]
        marcas = [{"archivo_id": n, "correcto":True} for n in ids]
        fila = llamada("POST", ruta+"/dictamen-juridico", juridico, data={"procede":"procedente", "documentos":json.dumps(marcas)})
        assert fila["estado"] == "dictaminada_juridico"
    if fila["estado"] == "dictaminada_juridico":
        datos = {"marca":"factible", "superficie_factible":ha, "justificacion_superficie":"Ensayo de superficie"}
        if programa in {"PSA","MFS"}:
            datos["puntuacion"]="35"
        if programa == "RHF":
            datos["conceptos"] = json.dumps({"modalidad_dos":"factible"})
        fila = llamada("POST", ruta+"/dictamen-tecnico", tokens["area_tecnica"], data=datos)
        assert fila["estado"] == "dictaminada_tecnico"
    assert fila["dictamen_juridico"] == "procedente" and fila["dictamen_tecnico"] == "factible"
    propuesta = llamada("GET", f"{RUTA_PROPUESTA}?convocatoria_id={convocatoria}", tokens["comite"])
    assert sum(len(p["ordenadas"]) for p in propuesta.values()) == 1
    item = propuesta[programa]["ordenadas"][0]
    assert item["fila"]["id"] == fila["id"] and item["fila"]["folio"] == fila["folio"]
    assert item["corte"] == "beneficiario" and item["monto"] > 0 and item["factores"]
    print(programa, ruta, fila["estado"], item["modalidad"], item["monto"], flush=True)
    return fila, item


def formalizar(fila, tokens):
    id_fila = fila["id"]
    if fila["estado"] == "resuelta":
        assert fila["resolucion"]["resultado"] == "aprobada"
        tecnica = tokens["area_tecnica"]
        ruta = f"/tecnica/adhesion/{id_fila}"
        adhesion = llamada("GET", ruta, tecnica)
        if adhesion["adhesion"] != "en_expediente":
            archivos = {p["clave"]: archivo() for p in adhesion["piezas"] if not p["documento_id"]}
            banco = {"banco":"BBVA México", "cuenta":"0000000", "clabe":"000000000000000000"} if adhesion["pide_clabe"] else {}
            adhesion = llamada("POST", ruta, tecnica, files=archivos, data={"instrumento":"adhesion", **banco})
        assert adhesion["adhesion"] == "en_expediente" and all(p["documento_id"] for p in adhesion["piezas"])
        finanzas = tokens["administracion_finanzas"]
        ruta = f"/finanzas/solicitudes/{id_fila}"
        detalle = llamada("GET", ruta, finanzas)
        assert detalle["nombre_predio"] == fila["nombre_predio"]
        cargas = {p["clave"]:archivo() for p in detalle["anexos"] if not p["documento_id"]}
        datos = {"formalizado":"si","compromisos":"Prueba de compromiso", "clabe":adhesion["clabe"]}
        fila = llamada("POST", ruta+"/contrato", finanzas, files={"archivo":archivo(),**cargas}, data=datos)
        assert fila["estado"] == "formalizada"
    assert fila["contrato"]["formalizado"]
    for compromiso in fila["contrato"]["compromisos"]:
        if not compromiso["marcado"] and fila["estado"] == "formalizada":
            fila = llamada("POST", f"/seguimiento/compromisos/{compromiso['id']}", tokens["seguimiento"],
                          data={"marcado":"si"})
    assert all(c["marcado"] for c in fila["contrato"]["compromisos"])
    print("Adhesión, contrato y compromiso", fila["programa"], flush=True)


def pedido(fila, item, orden, tokens, hoy):
    id_fila = fila["id"]
    delegacion = tokens["delegacion01"]
    ruta = f"/delegacion/pedidos/{id_fila}"
    dato = llamada("GET", f"{ruta}?orden={orden}", delegacion)
    assert dato["programa"] == fila["programa"] and dato["orden"] == orden
    assert dato["destino"] == ("fiduciaria" if fila["programa"] == "PSA" else "finanzas")
    assert Decimal(dato["monto_lista"]) == Decimal(str(item["monto"]))
    if dato["pedido"] == "sin_oficio":
        dato = llamada("POST", ruta, delegacion, data={"orden":str(orden), "medio":"transferencia"})
        assert dato["pedido"] == "oficio" and dato["oficio_id"]
    if dato["pedido"] == "oficio":
        dato = llamada("POST", f"/tecnica/pedidos/{id_fila}/turnar", tokens["area_tecnica"], data={"orden":str(orden)})
        assert dato["pedido"] == "turnado"
    if dato["pedido"] == "turnado":
        puesto = "fiduciaria" if dato["destino"] == "fiduciaria" else "administracion_finanzas"
        dato = llamada("POST", f"/{dato['destino']}/pedidos/{id_fila}", tokens[puesto],
                       data={"orden":str(orden),"fecha":hoy}, files={"archivo":archivo()})
    assert dato["pedido"] == "avisado" and dato["comprobante_id"]
    assert dato["medio"] == ("cheque" if fila["programa"] == "PSA" else "transferencia")
    print("Pedido avisado", dato["programa"], orden, dato["porcentaje"], dato["monto"], dato["destino"], flush=True)
    return dato


def confirmar(identificador, solicitante):
    fila = llamada("GET", f"/solicitudes/{identificador}", solicitante)
    for entrega in fila["entregas"]:
        if not entrega["confirmada"]:
            fila = llamada("POST", f"/entregas/{entrega['id']}/confirmar", solicitante)
    assert fila["entregas"] and all(e["confirmada"] for e in fila["entregas"])
    return fila


def seguimiento(fila, solicitante, tokens, hoy):
    identificador = fila["id"]
    ruta = f"/solicitudes/{identificador}"
    periodo = fila["periodo"]
    assert periodo["abierto"]
    if periodo["pide_aviso"] and not periodo["aviso"]:
        llamada("POST", ruta+"/aviso", solicitante, data={"fecha":hoy})
    for pieza in periodo["archivos_persona"]:
        if not pieza["documento_id"]:
            llamada("POST", ruta+"/informe", solicitante, data={"clave":pieza["clave"]}, files={"archivo":archivo()})
    delegacion = tokens["delegacion01"]
    control = f"/delegacion/seguimiento/{identificador}"
    for pieza in periodo["archivos_delegacion"]:
        if not pieza["documento_id"]:
            llamada("POST", control+"/archivo", delegacion, data={"clave":pieza["clave"]}, files={"archivo":archivo()})
    if periodo["marca_visita"]:
        if not periodo["visitas"]:
            medicion = {"lluvia":"400"} if fila["programa"] == "PSA" else {}
            registrada = llamada("POST", control+"/visitas", delegacion, data={"fecha":hoy, "medicion":json.dumps(medicion)},
                                files={"archivo":archivo()})
            periodo = registrada["periodo"]
            assert periodo["visitas"][0]["medicion"] == medicion
        visita = periodo["visitas"][0]
        if not visita["resultado"]:
            llamada("POST", control+f"/visitas/{visita['id']}", delegacion, data={"resultado":"cumplio"})
    ficha = llamada("GET", ruta, solicitante)
    assert ficha["periodo"]["paquete"]
    if ficha["periodo"]["marca"] != "completo":
        ficha = llamada("POST", "/seguimiento"+ruta+"/informe", tokens["seguimiento"], data={"marca":"completo"})
        assert ficha["periodo"]["marca"] == "completo"


def completar(fila, item, tokens, hoy):
    programa, id_fila = fila["programa"], fila["id"]
    assert fila["resolucion"]["acuerdo"] == f"A-REF-{programa}"
    if fila["estado"] != "cerrada":
        formalizar(fila, tokens)
        numero = CASOS[programa][0]
        solicitante = login(f"solicitante{numero:02d}@example.test", "solicitante")["token"]
        primero = pedido(fila, item, 1, tokens, hoy)
        assert primero["porcentaje"] == (100 if programa == "CC" else 70)
        fila = confirmar(id_fila, solicitante)
        seguimiento(fila, solicitante, tokens, hoy)
        if primero["porcentaje"] < 100:
            segundo = pedido(fila, item, 2, tokens, hoy)
            assert primero["porcentaje"] + segundo["porcentaje"] == 100
            fila = confirmar(id_fila, solicitante)
        assert sum(Decimal(e["monto"]) for e in fila["entregas"]) == Decimal(primero["monto_lista"])
        fila = llamada("POST", f"/seguimiento/solicitudes/{id_fila}/cierre", tokens["seguimiento"], data={"tipo":"cierre"})
    assert fila["estado"] == "cerrada" and fila["cierre"]["tipo"] == "cierre"
    assert len(fila["cierre"]["archivos"]) == 3 and all(a["documento_id"] for a in fila["cierre"]["archivos"])
    indicadores = llamada("GET", "/indicadores", tokens["uippe"])
    tablero = next(t for t in indicadores if t["programa"] == programa)
    assert tablero["beneficiario"] == 1 and tablero["padron"][0]["folio"] == fila["folio"]
    print("Cierre, tres archivos e indicador", programa, tablero["padron"][0]["monto"], flush=True)


def ejecutar():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concurrencia", action="store_true")
    parser.add_argument("--expedientes", nargs="+", choices=PROGRAMAS)
    parser.add_argument("--completar", action="store_true")
    args = parser.parse_args()
    tokens, abiertas, hoy = contexto()
    acceso(tokens)
    presupuesto(tokens, hoy, args.concurrencia)
    for programa in args.expedientes or []:
        fila, item = dictaminar(programa, abiertas[programa], tokens, hoy)
        if args.completar:
            completar(fila, item, tokens, hoy)


if __name__ == "__main__":
    ejecutar()
