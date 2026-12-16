from functools import partial

from app.general.errores import DatoInvalido
from app.general.visita import (
    Tramos,
    Visita,
    inventario,
    numero,
    opcion,
    porcentaje,
    texto,
)

ARBOLES = (
    "Pino ocote",
    "Pino triste",
    "Pino blanco",
    "Pino de altura",
    "Oyamel",
    "Encino",
    "Cedro blanco",
    "Mezquite",
    "Huizache",
    "Copal",
    "Tepehuaje",
    "Pinus hartwegii",
    "Pinus montezumae",
    "Pinus pseudostrobus",
    "Abies religiosa",
    "Quercus rugosa",
    "Alnus jorullensis",
)


def _arbol(especie: str) -> str:
    clave = especie.casefold()
    for nombre in ARBOLES:
        if nombre.casefold() == clave:
            return nombre
    raise DatoInvalido("La especie se elige de la lista de árboles")


def pieza(especie, fila):
    return {
        "especie": _arbol(especie),
        "arboles_ha": numero(fila.get("arboles_ha") or 0),
        "diametro": numero(fila.get("diametro") or 0, 500),
        "altura": numero(fila.get("altura") or 0, 200),
    }


CONCEPTOS = ("maderable", "navideno", "reforestacion")
ZONAS = ("semiarida", "templada", "tropical")

VISITA = Visita(
    declaracion=CONCEPTOS,
    parametros=(
        "zona_forestal",
        "densidad",
        "edad",
        "cobertura_comercial",
        "cobertura_natural",
        "incendio",
        "compensacion_carbono",
        *(f"tramo_{c}_zonas" for c in CONCEPTOS),
        *(f"tramo_{c}_{z}_{k}" for c in CONCEPTOS for z in ZONAS for k in ("densidad", "edad", "cobertura")),
    ),
    campos={
        "cobertura_bosque": texto,
        "cobertura_comercial": porcentaje,
        "cobertura_natural": porcentaje,
        "compensacion_carbono": opcion,
        "densidad": porcentaje,
        "edad": numero,
        "incendio": opcion,
        "inventario": partial(inventario, pieza=pieza),
        "sitios": partial(numero, maximo=500, entero=True),
        "zona_forestal": texto,
    },
    tramos=Tramos(
        conceptos=CONCEPTOS,
        medidas=(("densidad", 100), ("edad", None), ("cobertura", 100)),
        zonas=ZONAS,
        zona_obligatoria=True,
    ),
)
