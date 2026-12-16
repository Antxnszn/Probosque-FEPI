from functools import partial

from app.general.visita import Tramos, Visita, conteo, inventario, numero, opcion, porcentaje, texto


def pieza(especie, fila):
    return {"especie": especie, "plantas": conteo(fila.get("plantas") or 0)}


VISITA = Visita(
    campos={
        "area_natural": opcion,
        "comercializacion": opcion,
        "especies": texto,
        "inventario": partial(inventario, pieza=pieza),
        "numero_poligonos": partial(numero, entero=True),
        "pinus_patula": opcion,
        "preparacion_terreno": opcion,
        "siniestro": opcion,
        "sobrevivencia": porcentaje,
    },
    tramos=Tramos(
        conceptos=('mantenimiento_2023', 'mantenimiento_2024', 'mantenimiento_2025'),
        medidas=(('sobrevivencia', 100),),
        exige_superficie=True,
    ),
)
