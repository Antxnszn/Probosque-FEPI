"""Piezas documentales del cierre del apoyo."""

from app.general.periodo import CIERRE_ARCHIVOS


def texto_cierre(fila) -> str:
    if fila.cierre_tipo == "cierre":
        return "El apoyo quedó en cierre."
    if fila.cierre_tipo == "terminacion":
        return "El apoyo quedó en terminación."
    if fila.cierre_tipo == "reintegro":
        return "El apoyo quedó en reintegro. El depósito de lo ya ministrado ya está registrado."
    return ""


def piezas(fila) -> dict:
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in {c for _, c, _ in CIERRE_ARCHIVOS}}
    return {
        "tipo": fila.cierre_tipo or "",
        "texto": texto_cierre(fila),
        "archivos": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in CIERRE_ARCHIVOS
        ],
    }
