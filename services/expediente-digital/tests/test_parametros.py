"""El cliente propone mediciones, el expediente determina el contexto de la consulta."""

import json

import pytest
from app.infraestructura.clientes import http
from app.infraestructura.modelos import Solicitud
from test_comite import entorno as entorno
from test_comite import headers

RUTA = "/interno/v1/solicitudes/3/parametros"


def preparar(Session, programa, declaracion):
    with Session() as db:
        fila = db.get(Solicitud, 3)
        fila.programa = programa
        fila.tipo = "nucleo_agrario"
        fila.tiene_certificado = True
        fila.datos_tecnicos = {"prestador_nombre": "reservado", **declaracion}
        db.commit()


@pytest.mark.parametrize(
    "programa,declaracion,medicion,parametro,tono",
    [
        (
            "CC",
            {"maderable": "12"},
            {"zona_forestal": "templada", "edad": "3"},
            "Edad en Plantación maderable (12 ha), zona templada",
            "no_cumple",
        ),
        (
            "PSA",
            {"superficie_estatal": "450"},
            {"cuenca_alta": "60", "cuenca_media": "40"},
            "Superficie",
            "cumple",
        ),
        (
            "RHF",
            {"preservacion_2025": "3"},
            {"rhf_2025_zona": "calida", "rhf_2025_sobrevivencia": "40"},
            "Sobrevivencia de la preservación 2025 (3 ha)",
            "cumple",
        ),
        ("PS", {"comercial": "1"}, {"numero_poligonos": "7"}, "Polígonos del concepto I", "no_aplica"),
        ("MFS", {}, {"superficie_arbolada": "2"}, "Certificación FSC", "no_aplica"),
        ("MFS", {"fsc_cadena": "si"}, {}, "Certificación FSC", "registra"),
    ],
)
def test_solo_usa_la_solicitud_visible_y_no_persiste_la_vista_previa(
    entorno, monkeypatch, proveedores, programa, declaracion, medicion, parametro, tono
):
    cliente, Session, _ = entorno
    preparar(Session, programa, declaracion)

    def observar(origen, ruta, cuerpo, cabeceras):
        assert ruta == "/interno/v1/parametros"
        assert json.loads(cuerpo)["medicion"] == medicion
        assert not any(
            s in cuerpo.decode()
            for s in ("reservado", "Titular", "Toluca", "inventario", "dibujo", "prestador")
        )
        return proveedores.enviar(origen, ruta, cuerpo, cabeceras)

    monkeypatch.setattr(http, "enviar", observar)
    entrada = {
        "medicion": {
            **medicion,
            "programa": "OTRO",
            "dibujo_poligonos": "reservado",
            "inventario": "reservado",
        }
    }
    respuesta = cliente.post(RUTA, json=entrada, headers=headers("area_tecnica"))
    assert respuesta.status_code == 200, respuesta.text
    lectura = respuesta.json()
    assert lectura["referencia"] == 3 and lectura["programa"] == programa
    assert next(i for i in lectura["filas"] if i["parametro"] == parametro)["tono"] == tono
    with Session() as db:
        fila = db.get(Solicitud, 3)
        assert fila.informe_visita is None and fila.estado == "recibida"


def test_no_acepta_contexto_cliente_ni_delegacion_ajena(entorno):
    cliente, Session, _ = entorno
    datos = {"medicion": {}}
    assert cliente.post(RUTA, json=datos).status_code == 401
    assert cliente.post(RUTA, json=datos, headers=headers("delegacion")).status_code == 404
    assert (
        cliente.post(
            RUTA, json=datos, headers={**headers("delegacion"), "X-Delegacion": "Toluca"}
        ).status_code
        == 200
    )
    solicitante = headers("", "solicitante")
    assert cliente.post(RUTA, json=datos, headers=solicitante).status_code == 404
    assert cliente.post(RUTA, json=datos, headers={**solicitante, "X-Usuario-Id": "3"}).status_code == 200
    for k in ("programa", "tipo", "certificado", "declaracion", "limites"):
        assert cliente.post(RUTA, json={**datos, k: "otra"}, headers=headers()).status_code == 422
    preparar(Session, "OTRO", {})
    assert cliente.post(RUTA, json=datos, headers=headers()).status_code == 422


@pytest.mark.parametrize("cambio", [{"programa": "PS"}, {"referencia": 2}, {"filas": []}])
def test_rechaza_lectura_ajena_o_incompleta(entorno, monkeypatch, cambio):
    cliente, _, _ = entorno
    salida = {
        "referencia": 3,
        "programa": "CC",
        "filas": [
            {"parametro": "Edad", "medido": "4 años", "umbral": "4", "tono": "cumple", "etiqueta": "Cumple"}
        ],
    }
    monkeypatch.setattr(http, "enviar", lambda *args: (200, json.dumps({**salida, **cambio}).encode()))
    assert cliente.post(RUTA, json={"medicion": {}}, headers=headers()).status_code == 502
