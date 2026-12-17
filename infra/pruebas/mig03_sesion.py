"""Validación MIG-03 del acta de sesión del Comité en el proyecto aislado."""

import os
import time

from mig01_dictamen import BASE, CLIENTE, DICTAMINACION, SERVICIO, cabeceras, interno
from recorrido_aislado import contexto
from seed_demo import llamada

ASIENTOS = [
    {"id": "presidencia", "presencia": "estuvo", "voto": "aprueba"},
    {"id": "secretaria", "presencia": "estuvo", "voto": "aprueba"},
    {"id": "conafor", "presencia": "estuvo", "voto": "no_aprueba"},
    {"id": "semarnat", "presencia": "estuvo", "voto": "abstencion"},
    {"id": "chapingo", "presencia": "estuvo", "voto": "aprueba"},
    {"id": "colegio", "presencia": "estuvo", "voto": "aprueba"},
    {"id": "ampf", "presencia": "estuvo", "voto": "aprueba"},
    {"id": "pmc", "presencia": "no_estuvo", "voto": ""},
    {"id": "ejidos", "presencia": "no_estuvo", "voto": ""},
    {"id": "contraloria", "presencia": "estuvo", "voto": ""},
]


def acta(tokens, sesion, acuerdo):
    cuerpo = {"programa": "CC", "sesion": sesion, "acuerdo": acuerdo, "fecha": "2026-12-16", "asientos": ASIENTOS}
    permiso = CLIENTE.post(f"{BASE}/comite/acuse", json=cuerpo,
                           headers={"Authorization": f"Bearer {tokens['area_tecnica']}"})
    assert permiso.status_code == 403, permiso.text[:200]
    primera = llamada("POST", "/comite/acuse", tokens["comite"], json=cuerpo)
    assert primera.startswith(b"%PDF-"), primera[:80]
    segunda = llamada("POST", "/comite/acuse", tokens["comite"], json=cuerpo)
    assert segunda.startswith(b"%PDF-")
    return interno("GET", f"{DICTAMINACION}/interno/v1/sesiones-comite/CC/{sesion}/{acuerdo}",
                   headers=cabeceras("comite"))


def ejecutar():
    if os.environ.get("FEPI_DEMO_AISLADA") != "probosque-demo-aislado":
        raise RuntimeError("Solo se ejecuta en el entorno de demostración aislado")
    tokens, _abiertas, _hoy = contexto()
    sufijo = time.strftime("%H%M%S")
    sesion, acuerdo = f"MIG03-{sufijo}", f"A-{sufijo}"
    guardada = acta(tokens, sesion, acuerdo)
    assert guardada and guardada["version"] == 1 and not guardada["revertido"], guardada
    reversion = interno(
        "POST", f"{DICTAMINACION}/interno/v1/sesiones-comite/CC/{sesion}/{acuerdo}/reversion",
        headers={**cabeceras("comite"), "X-Operacion-ID": f"mig03-rev-{sufijo}"},
        json={"motivo": "Ensayo MIG-03"},
    )
    assert reversion["revertido"] is True and reversion["version"] == 2
    acuerdo_nuevo = f"A2-{sufijo}"
    nueva = acta(tokens, sesion, acuerdo_nuevo)
    assert nueva and nueva["version"] == 1 and not nueva["revertido"], nueva
    print(f"Sesión {sesion}: acta idempotente, PDF custodiado, reversión y nuevo acuerdo validados", flush=True)
    print("MIG-03 validado en el entorno aislado", flush=True)


if __name__ == "__main__":
    ejecutar()
