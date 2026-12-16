from types import SimpleNamespace as Fila

import pytest

from app.general.errores import DatoInvalido
from app.programas.periodo import autorizado_pago, paquete_listo, periodo_de, pide_clabe


@pytest.mark.parametrize(("programa", "evidencia", "cierre"), [
    ("CC", ["informe_509"], False), ("CC", [], True),
    ("PSA", ["informe_actividades", "informe_facturas", "informe_listas", "informe_fotografias"], True),
    ("RHF", ["formato_conclusion"], False), ("PS", ["verificacion_campo"], False),
    ("MFS", ["bitacora_auditoria"], False), ("MFS", ["informe_final"], False),
])
def test_evidencia_e_incumplimiento(programa, evidencia, cierre):
    fila = Fila(programa=programa, documentos=[Fila(clase=c) for c in evidencia],
                visitas=[Fila(cierre=cierre, resultado="")])
    assert paquete_listo(fila)
    fila.visitas[0].resultado = "incumplimiento"
    assert not paquete_listo(fila)
    fila.visitas[0].resultado = ""
    if evidencia:
        fila.documentos.pop()
    else:
        fila.visitas.clear()
    assert not paquete_listo(fila)


@pytest.mark.parametrize(("programa", "datos", "puesto"), [
    ("CC", {}, "administracion_finanzas"), ("PSA", {}, "fiduciaria"), ("RHF", {}, "administracion_finanzas"),
    ("MFS", {}, "administracion_finanzas"), ("PS", {"anio_establecimiento": "2025"}, None),
    ("PS", {"superficie_navidad": "3", "agave": "1"}, "administracion_finanzas"),
])
def test_area_de_pago_y_excepcion_bancaria(programa, datos, puesto):
    fila = Fila(programa=programa, datos_tecnicos=datos)
    assert pide_clabe(fila) == (puesto == "administracion_finanzas")
    for candidato in ("administracion_finanzas", "fiduciaria", "area_tecnica", "delegacion"):
        assert autorizado_pago(fila, candidato) == (candidato == puesto)


def test_periodo_exige_clave_valida():
    with pytest.raises(DatoInvalido):
        periodo_de("Otro")
