import json

from app.general.dictamen import PoliticaDictamen, Tecnica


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
    return {"conceptos": limpios}


DICTAMEN = PoliticaDictamen(
    criterio='Elegibilidad: tenencia y predio de al menos 0.5 ha. La restauración integral pide el proyecto técnico.',
    gabinete=factibilidad,
)
