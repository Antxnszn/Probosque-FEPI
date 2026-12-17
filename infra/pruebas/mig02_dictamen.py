"""Validación MIG-02 del dictamen técnico en el proyecto aislado.

Reutiliza la creación de expedientes sintéticos de MIG-01 y comprueba, para los
cinco programas, el acto técnico en Dictaminación, la proyección documental en
Expediente, el permiso del área técnica y el 410 del escritor anterior.
"""

import json
import os
import time

from mig01_dictamen import (
    CLIENTE,
    DICTAMINACION,
    EXPEDIENTE,
    SERVICIO,
    acto_directo,
    cabeceras,
    crear_cuenta,
    crear_expediente,
    dictaminar,
    interno,
)
from recorrido_aislado import CASOS, contexto
from seed_demo import llamada


def tecnico(programa, convocatoria, tokens, hoy):
    token = crear_cuenta(programa)
    fila = crear_expediente(programa, convocatoria, token, tokens["delegacion01"], hoy)
    fila = dictaminar(fila["id"], tokens["unidad_juridica"])
    datos = {
        "marca": "factible",
        "superficie_factible": CASOS[programa][1],
        "justificacion_superficie": "Ensayo MIG-02",
        "fundamentacion": "Fundamento sintético",
    }
    if programa in {"PSA", "MFS"}:
        datos["puntuacion"] = "35"
    if programa == "RHF":
        datos["conceptos"] = json.dumps({"modalidad_dos": "factible"})
    resultado = llamada("POST", f"/solicitudes/{fila['id']}/dictamen-tecnico", tokens["area_tecnica"], data=datos)
    assert resultado["estado"] == "dictaminada_tecnico", resultado["estado"]
    assert resultado["dictamen_tecnico"] == "factible"
    assert any(d["clase"] == "dictamen_tecnico" for d in resultado["archivos"])
    acto = interno("GET", f"{DICTAMINACION}/interno/v1/dictamenes-tecnicos/{fila['id']}", headers=SERVICIO)
    assert acto and acto["marca"] == "factible" and acto["version"] == 1, acto
    assert acto["documento_estado"] == "confirmado" and acto["documento_id"]
    anterior = CLIENTE.post(
        f"{EXPEDIENTE}/interno/v1/solicitudes/{fila['id']}/dictamen-tecnico",
        headers=cabeceras("area_tecnica"),
        data={"marca": "factible", "superficie_factible": CASOS[programa][1]},
    )
    assert anterior.status_code == 410, anterior.text[:200]
    return fila["id"]


def ejecutar():
    if os.environ.get("FEPI_DEMO_AISLADA") != "probosque-demo-aislado":
        raise RuntimeError("Solo se ejecuta en el entorno de demostración aislado")
    tokens, abiertas, hoy = contexto()
    for programa in ("CC", "PSA", "RHF", "PS", "MFS"):
        identificador = tecnico(programa, abiertas[programa], tokens, hoy)
        print(f"{programa}: acto técnico en Dictaminación, documento custodiado y escritor anterior en 410 ({identificador})", flush=True)
    print("MIG-02 validado en el entorno aislado", flush=True)


if __name__ == "__main__":
    ejecutar()
