"""Ejercicio fiscal, idempotencia, liberación y conciliación del libro presupuestal."""

from datetime import date

import pytest
from sqlalchemy import select

from app.general.errores import Conflicto, DatoInvalido
from app.infraestructura.modelos import MovimientoPresupuesto
from app.infraestructura.persistencia.presupuesto import (
    anotar_lista_publicada,
    conciliar,
    liberar_lista,
    marcas_publicadas,
    registrar_movimiento,
)
from test_validacion_superficie import cabeceras, entorno

RUTA = "/interno/v1/finanzas/presupuesto"
FINANZAS = "administracion_finanzas"


def movimiento(cliente, tipo, monto, programa="CC", fecha="2026-03-04", **otros):
    datos = {"programa": programa, "fecha": fecha, "tipo": tipo, "monto": str(monto), "motivo": "Prueba", **otros}
    return cliente.post(RUTA, headers=cabeceras(FINANZAS), json=datos)


def test_aislamiento_entre_ejercicios_y_programas(entorno):
    cliente, _ = entorno
    assert movimiento(cliente, "bolsa_asignada", 100, ejercicio=2026).status_code == 201
    assert movimiento(cliente, "bolsa_asignada", 250, ejercicio=2027, fecha="2027-02-01").status_code == 201
    assert movimiento(cliente, "bolsa_asignada", 60, programa="PSA", ejercicio=2026).status_code == 201

    del_2026 = cliente.get(RUTA, params={"programa": "CC", "ejercicio": 2026}, headers=cabeceras("comite")).json()
    del_2027 = cliente.get(RUTA, params={"programa": "CC", "ejercicio": 2027}, headers=cabeceras("comite")).json()
    psa_2026 = cliente.get(RUTA, params={"programa": "PSA", "ejercicio": 2026}, headers=cabeceras("comite")).json()
    assert (del_2026["techo"], del_2026["queda"]) == (100, 100)
    assert (del_2027["techo"], del_2027["queda"]) == (250, 250)
    assert (psa_2026["techo"], psa_2026["queda"]) == (60, 60)
    assert [m["tipo"] for m in del_2026["movimientos"][1:]] == ["bolsa_asignada"]
    assert [m["tipo"] for m in del_2027["movimientos"][1:]] == ["bolsa_asignada"]
    assert del_2026["ejercicios"] == [2026, 2027]
    assert cliente.get(RUTA, params={"programa": "CC", "ejercicio": 1999},
                       headers=cabeceras("comite")).status_code == 422
    assert cliente.get(RUTA, params={"programa": "CC", "ejercicio": "x"},
                       headers=cabeceras("comite")).status_code == 422


def test_ejercicio_sin_bolsa_no_hereda_la_base_de_2026(entorno):
    cliente, _ = entorno
    cuerpo = cliente.get(RUTA, params={"programa": "CC", "ejercicio": 2027}, headers=cabeceras("comite")).json()
    assert (cuerpo["techo"], cuerpo["queda"], cuerpo["bolsa_registrada"]) == (0, 0, False)


def test_insuficiencia_y_dos_asignaciones(entorno):
    cliente, _ = entorno
    assert movimiento(cliente, "bolsa_asignada", 100).status_code == 201
    assert movimiento(cliente, "bolsa_asignada", 1).status_code == 409
    assert movimiento(cliente, "adecuacion", 101).status_code == 422
    assert movimiento(cliente, "adecuacion", 40).status_code == 201
    assert movimiento(cliente, "adecuacion", 61).status_code == 422


def test_reintento_idempotente_y_conflicto_de_clave(entorno):
    cliente, Session = entorno
    primero = movimiento(cliente, "aportacion", 25, origen="estado", operacion_id="op-1")
    assert primero.status_code == 201
    repetido = movimiento(cliente, "aportacion", 25, origen="estado", operacion_id="op-1")
    assert repetido.status_code == 201
    assert repetido.json() == primero.json()
    with Session() as db:
        assert len(db.scalars(select(MovimientoPresupuesto)).all()) == 1
    incompatible = movimiento(cliente, "aportacion", 30, origen="estado", operacion_id="op-1")
    assert incompatible.status_code == 409


def test_liberacion_parcial_cancelacion_y_reasignacion(entorno):
    cliente, Session = entorno
    with Session() as db:
        registrar_movimiento(db, "CC", date(2026, 2, 1), 7, tipo="bolsa_asignada", monto=1000, motivo="Bolsa",
                             ejercicio=2026)
        anotar_lista_publicada(db, "CC", [(3, "300"), (4, "200")], "S", "A", date(2026, 3, 1), 7, 2026)
        db.commit()
        assert marcas_publicadas(db, 2026)["CC"] == {"3": 300, "4": 200}
        parcial = liberar_lista(db, "CC", 2026, [3], motivo="Corrección", acuerdo="A-2", sesion="S",
                                fecha=date(2026, 3, 2), usuario_id=7)
        db.commit()
        assert parcial["liberado"] == 300
        assert marcas_publicadas(db, 2026)["CC"] == {"4": 200}
        with pytest.raises(Conflicto):
            liberar_lista(db, "CC", 2026, [3], motivo="Otra", acuerdo="A-3", sesion="S",
                          fecha=date(2026, 3, 2), usuario_id=7)
        db.rollback()
        anotar_lista_publicada(db, "CC", [(5, "150")], "S", "A-4", date(2026, 3, 3), 7, 2026)
        db.commit()
        assert marcas_publicadas(db, 2026)["CC"] == {"4": 200, "5": 150}
        liberar_lista(db, "CC", 2026, [4, 5], motivo="Cancelación", acuerdo="A-5", sesion="S",
                      fecha=date(2026, 3, 4), usuario_id=7)
        db.commit()
        assert marcas_publicadas(db, 2026)["CC"] == {}
        anotar_lista_publicada(db, "CC", [(3, "400")], "S", "A-6", date(2026, 3, 5), 7, 2026)
        db.commit()
        assert marcas_publicadas(db, 2026)["CC"] == {"3": 400}
        resultado = conciliar(db, "CC", 2026)
        assert resultado["cuadra"], resultado["diferencias"]
        assert resultado["programas"][0]["disponible"] == 600


def test_la_publicacion_no_puede_pasar_de_la_bolsa(entorno):
    cliente, Session = entorno
    assert movimiento(cliente, "bolsa_asignada", 100).status_code == 201
    with Session() as db:
        with pytest.raises(DatoInvalido):
            anotar_lista_publicada(db, "CC", [(3, "150")], "S", "A", date(2026, 3, 5), 7, 2026)
        db.rollback()
        anotar_lista_publicada(db, "CC", [(3, "80")], "S", "A", date(2026, 3, 5), 7, 2026)
        db.commit()
        with pytest.raises(DatoInvalido):
            anotar_lista_publicada(db, "CC", [(4, "15"), (5, "10")], "S", "A", date(2026, 3, 5), 7, 2026)
        db.rollback()
        anotar_lista_publicada(db, "CC", [(4, "20")], "S", "A", date(2026, 3, 5), 7, 2026)
        db.commit()
    consulta = cliente.get(RUTA, params={"programa": "CC", "ejercicio": 2026}, headers=cabeceras("comite")).json()
    assert consulta["queda"] == 0


def test_conciliacion_detecta_marcas_inconsistentes(entorno):
    cliente, Session = entorno
    with Session() as db:
        db.add(MovimientoPresupuesto(
            programa="CC", ejercicio=2026, tipo="lista_publicada", monto=100,
            fuente="ordinario", fecha=date(2026, 3, 1), motivo="", acuerdo="", origen="", sesion="",
            usuario_id=7,
        ))
        db.add(MovimientoPresupuesto(
            programa="CC", ejercicio=2026, tipo="lista_publicada", monto=0,
            fuente="ordinario", fecha=date(2026, 3, 1), motivo="", acuerdo="", origen="", sesion="",
            usuario_id=7,
        ))
        db.commit()
        resultado = conciliar(db, "CC", 2026)
        assert not resultado["cuadra"]
        motivos = [diferencia["motivo"] for diferencia in resultado["diferencias"]]
        assert "Monto no positivo" in motivos
        assert "Las marcas no cuadran con lo publicado" in motivos
    respuesta = cliente.get(f"{RUTA}/conciliacion", params={"programa": "CC", "ejercicio": 2026},
                            headers=cabeceras("comite"))
    assert respuesta.status_code == 200
    assert respuesta.json()["cuadra"] is False


def test_fuente_de_financiamiento(entorno):
    cliente, Session = entorno
    assert movimiento(cliente, "aportacion", 10, origen="estado", fuente="inventada").status_code == 422
    assert movimiento(cliente, "aportacion", 10, origen="estado").status_code == 201
    assert movimiento(cliente, "bolsa_asignada", 20, fuente="fideicomiso").status_code == 201
    with Session() as db:
        fuentes = [m.fuente for m in db.scalars(select(MovimientoPresupuesto).order_by(MovimientoPresupuesto.id))]
        assert fuentes == ["estado", "fideicomiso"]
