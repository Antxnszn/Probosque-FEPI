"""Caracterización del libro y su transacción, sin atribuir validez normativa a los datos."""

from datetime import date

import pytest
from sqlalchemy import select

from app.infraestructura.modelos import MovimientoPresupuesto
from app.infraestructura.persistencia.presupuesto import anotar_lista_publicada
from test_validacion_superficie import cabeceras, entorno

RUTA = "/interno/v1/finanzas/presupuesto"
FINANZAS = "administracion_finanzas"


def movimiento(cliente, tipo, monto, puesto=FINANZAS, **otros):
    datos = {"programa": "CC", "fecha": "2026-03-04", "tipo": tipo, "monto": str(monto), "motivo": "Prueba", **otros}
    return cliente.post(RUTA, headers=cabeceras(puesto), json=datos)


@pytest.mark.parametrize("clave", ["CC", "PSA", "RHF", "PS", "MFS"])
def test_mismos_datos_por_lector_y_separacion_por_programa(entorno, clave):
    cliente, _ = entorno
    alta = movimiento(cliente, "bolsa_asignada", 200, programa=clave)
    assert alta.status_code == 201
    cuerpo = alta.json()
    assert cuerpo["programa"] == clave
    assert cuerpo["queda"] == cuerpo["techo"] == 200
    assert cuerpo["recurso"] == ("fideicomiso" if clave == "PSA" else "ordinario")
    assert [p["programa"] for p in cuerpo["programas"] if p["bolsa_registrada"]] == [clave]
    for lector in [FINANZAS, "area_tecnica", "comite"]:
        respuesta = cliente.get(RUTA, params={"programa": clave, "ejercicio": 2026}, headers=cabeceras(lector))
        assert respuesta.status_code == 200
        assert respuesta.json() == cuerpo
    assert movimiento(cliente, "bolsa_asignada", 100, programa=clave).status_code == 409


def test_movimientos_validan_origen_rol_y_saldo(entorno):
    cliente, _ = entorno
    assert movimiento(cliente, "aportacion", 1, puesto="comite").status_code == 403
    assert movimiento(cliente, "aportacion", 1, origen="otro").status_code == 422
    assert movimiento(cliente, "reintegro", 1).status_code == 422
    assert movimiento(cliente, "bolsa_asignada", 1, programa="X").status_code == 422
    assert movimiento(cliente, "bolsa_asignada", 100).status_code == 201
    assert movimiento(cliente, "aportacion", 25, origen="estado").status_code == 201
    assert movimiento(cliente, "adecuacion", 126).status_code == 422
    assert movimiento(cliente, "adecuacion", 40).status_code == 201
    resultado = movimiento(cliente, "reintegro", 2, acuerdo="A").json()
    assert resultado["queda"] == resultado["techo"] == 87
    assert [m["queda"] for m in resultado["movimientos"][1:]] == [100, 125, 85, 87]


def test_incrementos_sin_doble_cargo_y_rollback(entorno):
    cliente, Session = entorno
    assert movimiento(cliente, "bolsa_asignada", 200).status_code == 201
    with Session() as db:
        def publicar(montos):
            anotar_lista_publicada(db, "CC", montos, "S", "A", date(2026, 3, 5), 3, 2026)
        publicar([(3, "15.50"), (4, "2"), (5, "")])
        publicar([(3, "15.50"), (4, "1")])
        publicar([(3, "20")])
        db.commit()
        publicar([(3, "50")])
        db.rollback()
        filas = db.scalars(select(MovimientoPresupuesto).order_by(MovimientoPresupuesto.id)).all()
        assert [x.monto for x in filas] == [200, 18, 4]
        assert filas[-1].detalle["solicitudes"] == {"3": 20, "4": 2}
    lectura = cliente.get(RUTA, headers=cabeceras("comite")).json()
    assert (lectura["techo"], lectura["queda"]) == (200, 178)
    assert lectura["movimientos"][-1]["queda"] == lectura["queda"]
