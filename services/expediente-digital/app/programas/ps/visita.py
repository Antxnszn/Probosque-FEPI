from functools import partial

from app.general.visita import (
    Tramos,
    Visita,
    conteo,
    inventario,
    numero,
    opcion,
    porcentaje,
    texto,
)
from app.programas.ps.postulacion import CAMPOS_DINERO_PS


def pieza(especie, fila):
    return {"especie": especie, "plantas": conteo(fila.get("plantas") or 0)}


MANTENIMIENTO = tuple(k for k in CAMPOS_DINERO_PS if k.startswith("mantenimiento_"))

VISITA = Visita(
    declaracion=(*CAMPOS_DINERO_PS, "superficie_navidad"),
    parametros=(
        "area_natural",
        "comercializacion",
        "especies",
        "numero_poligonos",
        "pinus_patula",
        "preparacion_terreno",
        "siniestro",
        "sobrevivencia",
        *(f"ps_{k.removeprefix('mantenimiento_')}_sobrevivencia" for k in MANTENIMIENTO),
    ),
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
    campos_lista=("preparacion_terreno", "siniestro"),
    tramos=Tramos(
        conceptos=MANTENIMIENTO,
        medidas=(("sobrevivencia", 100),),
        exige_superficie=True,
    ),
)
