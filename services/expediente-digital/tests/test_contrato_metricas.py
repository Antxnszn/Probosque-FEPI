import json
from types import SimpleNamespace as Fila

from fastapi import HTTPException
import pytest

from app.infraestructura.clientes import http
from app.infraestructura.clientes.metricas import indicadores


def fila():
    return Fila(
        programa="RHF", resolucion=Fila(resultado="aprobada"), validacion_superficie={}, wkt="polígono",
        superficie_ha="5.50", pedidos=[Fila(monto="600", estado="turnado"), Fila(monto="200", estado="avisado")],
        informe_visita={"datos": {"plantas_vistas": "3", "observaciones": "texto reservado"}},
        visitas=[Fila(id=4, fecha="2026-10-20", medicion={"plantas_vistas": 6}),
                 Fila(id=3, fecha="2026-10-20", medicion={"plantas_vistas": 2})],
        datos_tecnicos={"prestador_nombre": "dato privado"}, nombre_solicitante="Persona titular",
        nombre_predio="Terreno", municipio="Toluca", folio="RHF-608",
    )


def test_lote_sin_identidad_y_con_avisos_reales(monkeypatch, proveedores):
    llamadas = []

    def observar(origen, ruta, cuerpo, cabeceras):
        llamadas.append(ruta)
        for dato in ("Persona titular", "RHF-608", "dato privado", "texto reservado", "Terreno", "Toluca"):
            assert dato not in cuerpo.decode()
        return proveedores.enviar(origen, ruta, cuerpo, cabeceras)

    monkeypatch.setattr(http, "enviar", observar)
    registros = indicadores([fila(), fila()])
    assert llamadas == ["/interno/v1/indicadores"]
    assert registros[2]["disponibles"][1]["valor"] == "12"
    assert registros[2]["padron"][1] == {
        "nombre": "Persona titular", "folio": "RHF-608", "predio": "Terreno",
        "municipio": "Toluca", "hectareas": "5.5 ha", "monto": "$200.00",
    }


def test_respuesta_con_referencias_de_otro_padron(monkeypatch, proveedores):
    def alterar(*args):
        estado, cuerpo = proveedores.enviar(*args)
        tablas = json.loads(cuerpo)
        tablas[2]["padron"][0]["referencia"] = 12
        return estado, json.dumps(tablas).encode()

    monkeypatch.setattr(http, "enviar", alterar)
    with pytest.raises(HTTPException) as error:
        indicadores([fila()])
    assert error.value.status_code == 502
