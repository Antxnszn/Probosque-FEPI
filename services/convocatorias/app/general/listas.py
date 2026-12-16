"""Lectura y actualización compatible con listas sin envoltorio de versión."""

from app.programas import CATALOGO, programa_de


def _publicacion(item: dict) -> dict:
    return {
        "tipo": item.get("tipo") or "primera",
        "sesion": item.get("sesion") or "",
        "acuerdo": item.get("acuerdo") or "",
        "fecha": item.get("fecha") or "",
        "pdf_id": item.get("pdf_id"),
        "beneficiarios": item.get("beneficiarios") or [],
        "espera": item.get("espera") or [],
        "no_factibles": item.get("no_factibles") or [],
    }


def listar_versiones(guardadas: dict) -> list[dict]:
    listas = []
    for clave in CATALOGO:
        item = guardadas.get(clave)
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("vigente"), dict):
            vigente = _publicacion(item["vigente"])
            anteriores = [_publicacion(anterior) for anterior in item.get("anteriores") or [] if isinstance(anterior, dict)]
        else:
            vigente = _publicacion(item)
            anteriores = []
        nombre = item.get("nombre_programa") or programa_de(clave).nombre
        listas.append({"programa": clave, "nombre_programa": nombre, "vigente": vigente, "anteriores": anteriores})
    return listas


def historico(anterior: dict) -> list[dict]:
    if isinstance(anterior.get("vigente"), dict):
        return [anterior["vigente"], *[item for item in anterior.get("anteriores") or [] if isinstance(item, dict)]]
    if anterior.get("beneficiarios") is not None or anterior.get("pdf_id"):
        return [anterior]
    return []
