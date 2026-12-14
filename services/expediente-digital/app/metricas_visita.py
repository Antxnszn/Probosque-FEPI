"""Cifras de UIPPE que salen de la última lectura de la visita.

Las toneladas usan las mismas ecuaciones que CarbonService, versión CARBON-1.0.
Este servicio no importa ese módulo. El volumen es una lámina: la lluvia baja
según la pendiente y no pasa de la infiltración del suelo en una hora.
"""
from decimal import Decimal

# a * DAP^b * altura^c, en kg de biomasa seca por árbol. c vacío omite la altura.
PERFILES = {
    "pinus_hartwegii": {"nombre": "Pinus hartwegii", "fraccion": 0.47, "co2": 3.6667, "a": 0.0526, "b": 1.987, "c": 0.852},
    "pinus_montezumae": {"nombre": "Pinus montezumae", "fraccion": 0.47, "co2": 3.6667, "a": 0.0489, "b": 2.012, "c": 0.891},
    "pinus_pseudostrobus": {"nombre": "Pinus pseudostrobus", "fraccion": 0.47, "co2": 3.6667, "a": 0.0512, "b": 2.045, "c": 0.865},
    "abies_religiosa": {"nombre": "Abies religiosa", "fraccion": 0.48, "co2": 3.6667, "a": 0.0612, "b": 1.915, "c": 0.923},
    "quercus_rugosa": {"nombre": "Quercus rugosa", "fraccion": 0.48, "co2": 3.6667, "a": 0.0841, "b": 2.312, "c": None},
    "alnus_jorullensis": {"nombre": "Alnus jorullensis", "fraccion": 0.46, "co2": 3.6667, "a": 0.0654, "b": 2.195, "c": None},
}


ALIAS = {
    "pino de altura": "pinus_hartwegii",
    "pino de las alturas": "pinus_hartwegii",
    "pino blanco": "pinus_montezumae",
    "pino moctezuma": "pinus_montezumae",
    "oyamel": "abies_religiosa",
    "abeto sagrado": "abies_religiosa",
    "encino": "quercus_rugosa",
    "encino quiebra-hacha": "quercus_rugosa",
    "roble": "quercus_rugosa",
    "aile": "alnus_jorullensis",
    "aliso": "alnus_jorullensis",
    "pino lacio": "pinus_pseudostrobus",
    "chamite": "pinus_pseudostrobus",
}


def perfil_de(nombre: str) -> dict | None:
    texto = " ".join(str(nombre or "").split()).lower()
    if not texto:
        return None
    clave = ALIAS.get(texto) or texto.replace(" ", "_")
    if clave in PERFILES:
        return PERFILES[clave]
    for perfil in PERFILES.values():
        if perfil["nombre"].lower() == texto:
            return perfil
    return None


def _numero(valor) -> float:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return 0.0
    if numero < 0 or numero != numero or numero == float("inf"):
        return 0.0
    return numero


def toneladas_co2e(inventario, area_ha: Decimal) -> tuple[float, bool]:
    """Suma de toneladas de bióxido de carbono y si alguna especie tuvo ecuación."""
    area = float(area_ha)
    if area <= 0 or not isinstance(inventario, list):
        return 0.0, False
    total = 0.0
    alguna = False
    for fila in inventario:
        if not isinstance(fila, dict):
            continue
        perfil = perfil_de(str(fila.get("especie") or ""))
        if perfil is None:
            continue
        densidad = _numero(fila.get("arboles_ha"))
        diametro = _numero(fila.get("diametro"))
        altura = _numero(fila.get("altura"))
        if densidad <= 0 or diametro <= 0:
            continue
        alguna = True
        if perfil["c"] is None:
            biomasa = perfil["a"] * (diametro ** perfil["b"])
        else:
            if altura <= 0:
                continue
            biomasa = perfil["a"] * (diametro ** perfil["b"]) * (altura ** perfil["c"])
        arboles = int(round(densidad * area))
        seca = (biomasa * arboles) / 1000.0
        total += seca * perfil["fraccion"] * perfil["co2"]
    return total, alguna


def volumen_m3(superficie_ha: Decimal, cuenca_alta, lluvia, infiltracion, pendiente) -> float | None:
    """Metros cúbicos. La lámina es la lluvia reducida por la pendiente, tope una hora de infiltración."""
    if cuenca_alta in (None, "") or lluvia in (None, "") or infiltracion in (None, "") or pendiente in (None, ""):
        return None
    cuenca = _numero(cuenca_alta)
    agua = _numero(lluvia)
    suelo = _numero(infiltracion)
    slope = min(_numero(pendiente), 100.0)
    if cuenca <= 0 or agua < 0 or suelo < 0:
        return None
    hectareas = float(superficie_ha) * cuenca / 100.0
    if hectareas <= 0:
        return None
    lamina = min(agua * (1.0 - slope / 100.0), suelo)
    return hectareas * 10.0 * lamina


def texto_cantidad(numero: float, unidad: str) -> str:
    return f"{numero:,.2f} {unidad}"
