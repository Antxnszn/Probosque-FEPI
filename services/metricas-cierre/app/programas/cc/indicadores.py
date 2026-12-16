"""Indicadores de captura con los coeficientes históricos de CARBON-1.0."""

from decimal import Decimal

from app.general.indicadores import Registro, dinero, numero, texto_cantidad, texto_hectareas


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
        densidad = numero(fila.get("arboles_ha"))
        diametro = numero(fila.get("diametro"))
        altura = numero(fila.get("altura"))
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


def _toneladas(filas: list[Registro]) -> str:
    total = 0.0
    hubo = False
    alguna = False
    for fila in filas:
        inventario = fila.ultima("inventario").get("inventario")
        if not inventario:
            continue
        hubo = True
        suma, calculo = toneladas_co2e(inventario, fila.superficie)
        if calculo:
            alguna = True
            total += suma
    if not hubo:
        return "Sin muestreo"
    if not alguna:
        return "Sin ecuación"
    return texto_cantidad(total, "t")


def indicadores(filas: list[Registro]) -> list[dict]:
    hectareas = sum((fila.superficie for fila in filas), Decimal(0))
    monto = sum((fila.monto for fila in filas), Decimal(0))
    return [
        {"nombre": "Hectáreas conservadas", "valor": texto_hectareas(hectareas)},
        {"nombre": "Toneladas de bióxido de carbono", "valor": _toneladas(filas)},
        {"nombre": "Montos avisados", "valor": dinero(monto)},
        {"nombre": "Personas en el padrón", "valor": str(len(filas))},
    ]
