import json
from decimal import Decimal, InvalidOperation

from app.general.dictamen import PoliticaDictamen, Tecnica

GRUPOS = {
    "modalidad_uno": ("modalidad_uno",),
    "modalidad_dos": ("modalidad_dos",),
    "bosques_agua": ("bosques_agua",),
    "preservacion": ("preservacion_2023", "preservacion_2024", "preservacion_2025"),
}


def _hectarea(valor) -> Decimal:
    texto = str(valor or "").strip().replace(",", ".")
    if not texto:
        return Decimal(0)
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        return Decimal(0)
    if not numero.is_finite() or numero <= 0:
        return Decimal(0)
    return numero


def suma_factible(conceptos: dict, cantidades: dict) -> Decimal:
    """Suma las hectáreas pedidas de los conceptos marcados factibles."""
    total = Decimal(0)
    for clave, marca in conceptos.items():
        if marca != "factible":
            continue
        for campo in GRUPOS.get(clave, ()):
            total += _hectarea(cantidades.get(campo))
    return total


def factibilidad(fila: Tecnica, valor: str) -> dict:
    if not fila.conceptos.strip():
        return {}
    try:
        crudos = json.loads(fila.conceptos)
    except json.JSONDecodeError as exc:
        raise ValueError("La factibilidad por concepto no se pudo leer") from exc
    permitidos = {"modalidad_uno", "modalidad_dos", "bosques_agua", "preservacion"}
    if not isinstance(crudos, dict) or not crudos or set(crudos) - permitidos:
        raise ValueError("La factibilidad por concepto no corresponde a Restauración")
    limpios = {}
    for clave_concepto, marca_concepto in crudos.items():
        valor_concepto = str(marca_concepto).strip().lower()
        if valor_concepto not in {"factible", "no_factible"}:
            raise ValueError("Cada concepto es factible o no factible")
        limpios[clave_concepto] = valor_concepto
    if valor == "factible" and not any(item == "factible" for item in limpios.values()):
        raise ValueError("Una solicitud factible necesita al menos un concepto factible")
    if fila.cantidades.strip():
        try:
            cantidades = json.loads(fila.cantidades)
        except json.JSONDecodeError as exc:
            raise ValueError("Las hectáreas de los conceptos no se pudieron leer") from exc
        if not isinstance(cantidades, dict):
            raise ValueError("Las hectáreas de los conceptos no se pudieron leer")
        esperado = suma_factible(limpios, cantidades)
        if fila.superficie != esperado and not (fila.superficie is None and esperado == 0):
            raise ValueError("La superficie factible es la suma de los conceptos factibles")
    return {"conceptos": limpios}


DICTAMEN = PoliticaDictamen(
    criterio='Elegibilidad: tenencia y predio de al menos 0.5 ha. La restauración integral pide el proyecto técnico.',
    gabinete=factibilidad,
)
