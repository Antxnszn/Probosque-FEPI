"""Reglas de visibilidad de una convocatoria según quien consulta."""


def administra(quien: dict) -> bool:
    return quien["clase"] == "personal" and quien["puesto"] == "convocatorias"


def visible(fila, quien: dict) -> bool:
    if administra(quien) or quien.get("puesto") == "super_admin":
        return True
    return fila.estado in {"publicada", "historica"}
