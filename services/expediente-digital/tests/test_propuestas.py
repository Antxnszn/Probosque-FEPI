"""Propuesta autorizada, sin escritura y elaborada por los dos proveedores reales."""

import json

import pytest
from app.infraestructura.clientes import http
from app.infraestructura.modelos import MovimientoPresupuesto, Solicitud
from sqlalchemy import select
from test_comite import entorno as entorno
from test_comite import headers
from test_presupuesto import movimiento
from test_publicacion_listas import publicar

RUTA = "/interno/v1/listas/propuesta"


def preparar(Session, programa, tecnicos=None, visita=None):
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = programa
        fila.folio = "Prueba-1"
        fila.nombre_predio = "Nombre reservado"
        fila.validacion_superficie = {"dictamen_superficie": {"superficie_factible": "20", "puntuacion": 35}}
        fila.datos_tecnicos = {"dato_irrelevante": "secreto", **(tecnicos or {})}
        fila.informe_visita = {"datos": {"inventario": ["privado"], **(visita or {})}}
        db.commit()


@pytest.mark.parametrize(
    "clave,tecnicos,visita,monto,modalidad",
    [
        ("CC", {"reforestacion": "21"}, {}, 40000, "Reforestación"),
        (
            "PSA",
            {},
            {"cuenca_alta": "51", "tramos": [{"concepto": "templado", "cobertura": "80"}]},
            70000,
            "N/A",
        ),
        (
            "RHF",
            {"modalidad_uno": "10"},
            {"tramos": [{"concepto": "preservacion_2025", "sobrevivencia": "70"}]},
            300000,
            "Modalidad uno",
        ),
        ("PS", {"maderable": "2", "superficie_navidad": "2"}, {}, 20000, "Establecimiento, Navidad"),
        ("MFS", {"etf_maderable": "si"}, {}, 30000, "Estudio maderable"),
    ],
)
def test_propuestas_de_ambos_lectores_usan_el_libro_y_el_expediente(
    entorno, clave, tecnicos, visita, monto, modalidad
):
    cliente, Session, _ = entorno
    preparar(Session, clave, tecnicos, visita)
    saldo = movimiento(cliente, "bolsa_asignada", monto, programa=clave).json()
    for rol in ("area_tecnica", "comite"):
        respuesta = cliente.get(RUTA, headers=headers(rol))
        assert respuesta.status_code == 200, respuesta.text
        propuesta = respuesta.json()
        assert {k: p["bolsa"] for k, p in propuesta.items()} == {
            p["programa"]: p["queda"] for p in saldo["programas"]
        }
        programa = propuesta[clave]
        assert programa["queda"] == 0 and not programa["publicada"] and programa["pendientes"] == 0
        assert len(programa["ordenadas"]) == 1
        fila = programa["ordenadas"][0]
        assert fila["fila"]["folio"] == "Prueba-1" and fila["fila"]["nombre_predio"] == "Nombre reservado"
        assert (fila["monto"], fila["modalidad"], fila["corte"]) == (monto, modalidad, "beneficiario")
        assert propuesta["CC"]["no_factibles"][0]["fila"]["id"] == 2
        if clave == "PSA":
            assert "cobertura de bosque templado 8" in fila["factores"]
        if clave == "RHF":
            assert "sobrevivencia de 70 %" in fila["factores"]
        assert "Titular" not in respuesta.text and "secreto" not in respuesta.text
    with Session() as db:
        assert len(list(db.scalars(select(MovimientoPresupuesto)))) == 1
    assert not cliente.get(RUTA + "?convocatoria_id=99", headers=headers()).json()[clave]["ordenadas"]


def test_sin_identidades_por_lote_y_con_saldo_posterior_a_una_publicacion(entorno, monkeypatch, proveedores):
    cliente, Session, _ = entorno
    preparar(Session, "CC")
    assert movimiento(cliente, "bolsa_asignada", 2500).status_code == 201
    assert publicar(cliente).status_code == 200
    rutas = []

    def observar(origen, ruta, cuerpo, cabeceras):
        rutas.append(ruta)
        for dato in ("Titular", "Nombre reservado", "Prueba-1", "secreto", "privado", "cuenta_id", "Toluca"):
            assert dato not in cuerpo.decode()
        return proveedores.enviar(origen, ruta, cuerpo, cabeceras)

    monkeypatch.setattr(http, "enviar", observar)
    tablero = cliente.get(RUTA + "?convocatoria_id=1", headers=headers()).json()["CC"]
    assert tablero["bolsa"] == 1300 and tablero["publicada"]
    assert tablero["ordenadas"][0]["corte"] == "espera"
    assert rutas == ["/interno/v1/situaciones", "/interno/v1/cotizaciones", "/interno/v1/propuestas"]


def test_ajuste_persistido_y_datos_desconocidos(entorno):
    cliente, Session, _ = entorno
    preparar(Session, "CC")
    ajuste = "/interno/v1/listas/solicitudes/1/superficie"
    assert cliente.put(ajuste, headers=headers(), json={"superficie": "2,5"}).status_code == 200
    ordenada = cliente.get(RUTA, headers=headers()).json()["CC"]["ordenadas"][0]
    assert ordenada["ajuste"] == "2.5" and ordenada["hectareas"] == 2.5 and ordenada["monto"] == 5000
    assert cliente.put(ajuste, headers=headers(), json={"superficie": "21"}).status_code == 422
    preparar(Session, "OTRO")
    assert cliente.get(RUTA, headers=headers()).status_code == 422


def test_rechazos_de_acceso_antes_de_consultar_proveedores(entorno, monkeypatch):
    cliente, _, _ = entorno
    monkeypatch.setattr(http, "enviar", lambda *args: pytest.fail("evaluación sin permiso"))
    assert cliente.get(RUTA).status_code == 401
    assert cliente.get(RUTA, headers=headers("administracion_finanzas")).status_code == 403
    assert cliente.get(RUTA, headers=headers("comite", "solicitante")).status_code == 403


@pytest.mark.parametrize(
    "defecto", ["cotizacion_ajena", "duplicado", "faltante", "saldo", "partidas", "caida"]
)
def test_rechaza_respuesta_incompleta_o_ajena(entorno, monkeypatch, proveedores, defecto):
    cliente, Session, _ = entorno
    preparar(Session, "CC")

    def alterar(origen, ruta, cuerpo, cabeceras):
        estado, contenido = proveedores.enviar(origen, ruta, cuerpo, cabeceras)
        datos = json.loads(contenido)
        if ruta.endswith("/cotizaciones") and defecto == "cotizacion_ajena":
            datos[0]["referencia"] = 9
        if ruta.endswith("/propuestas"):
            if defecto == "duplicado":
                datos["CC"]["ordenadas"] *= 2
            elif defecto == "faltante":
                datos["CC"]["no_factibles"] = []
            elif defecto == "partidas":
                del datos["PSA"]
            elif defecto == "saldo":
                datos["CC"]["bolsa"] += 100
            elif defecto == "caida":
                raise TimeoutError()
        return estado, json.dumps(datos).encode()

    monkeypatch.setattr(http, "enviar", alterar)
    respuesta = cliente.get(RUTA, headers=headers())
    assert respuesta.status_code == (503 if defecto == "caida" else 502)
    with Session() as db:
        assert not list(db.scalars(select(MovimientoPresupuesto)))


def test_traza_unica_de_la_consulta_a_los_proveedores(entorno, monkeypatch, proveedores):
    cliente, Session, _ = entorno
    preparar(Session, "MFS")
    trazas = []

    def observar(origen, ruta, cuerpo, cabeceras):
        trazas.append(cabeceras["X-Request-ID"])
        return proveedores.enviar(origen, ruta, cuerpo, cabeceras)

    monkeypatch.setattr(http, "enviar", observar)
    traza = "0123456789abcdef" * 2
    for entrada in (traza, "invalida"):
        respuesta = cliente.get(RUTA, headers={**headers(), "X-Request-ID": entrada})
        recibida = respuesta.headers["X-Request-ID"]
        assert respuesta.status_code == 200 and respuesta.json()["MFS"]["ordenadas"]
        assert trazas == [recibida] * 3
        assert (recibida == traza) == (entrada == traza)
        assert len(recibida) == 32 and int(recibida, 16)
        trazas.clear()
