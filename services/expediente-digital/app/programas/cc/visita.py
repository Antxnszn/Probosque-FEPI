from functools import partial

from app.general.visita import Tramos, Visita, inventario, numero, opcion, porcentaje, texto
from app.general.errores import DatoInvalido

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


VISITA = Visita(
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
        conceptos=('maderable', 'navideno', 'reforestacion'),
        medidas=(('densidad', 100), ('edad', None), ('cobertura', 100)),
        zonas=('semiarida', 'templada', 'tropical'),
        zona_obligatoria=True,
    ),
)
