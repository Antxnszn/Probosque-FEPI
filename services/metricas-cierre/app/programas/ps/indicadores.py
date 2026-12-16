from decimal import Decimal

from app.general.indicadores import Registro, texto_hectareas


def _especies_vistas(filas: list[Registro]) -> tuple[str, str]:
    totales: dict[str, int] = {}
    for fila in filas:
        for item in fila.ultima("inventario").get("inventario") or []:
            if not isinstance(item, dict):
                continue
            nombre = " ".join(str(item.get("especie") or "").split())
            if not nombre:
                continue
            try:
                plantas = int(Decimal(str(item.get("plantas") or 0)))
            except Exception:
                plantas = 0
            totales[nombre] = totales.get(nombre, 0) + plantas
    if totales:
        texto = ", ".join(f"{nombre} {cantidad:,}" for nombre, cantidad in sorted(totales.items()))
        return texto, f"{sum(totales.values()):,}"
    nombres = sorted({
        str(fila.inicial.get("especies") or "").strip()
        for fila in filas
    } - {""})
    return (", ".join(nombres) if nombres else "Sin anotación"), "Sin conteo"


def indicadores(filas: list[Registro]) -> list[dict]:
    hectareas = sum((fila.superficie for fila in filas), Decimal(0))
    especies, plantas = _especies_vistas(filas)
    return [
        {"nombre": "Superficie reconvertida", "valor": texto_hectareas(hectareas)},
        {"nombre": "Especies vistas", "valor": especies},
        {"nombre": "Plantas vistas", "valor": plantas},
    ]
