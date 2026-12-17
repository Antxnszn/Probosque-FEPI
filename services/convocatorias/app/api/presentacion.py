"""Conversión de filas persistidas al contrato de respuesta."""

from datetime import date

from app.general.listas import listar_versiones
from app.general.publicacion import lectura
from app.infraestructura import archivos
from app.infraestructura.modelos import Convocatoria
from app.programas import programa_de


def _resultado(fila: Convocatoria) -> dict | None:
    anexo = next(
        (
            item
            for item in reversed(list(fila.anexos))
            if item.tipo == "resultado" and item.origen == "comite" and not item.programa
        ),
        None,
    )
    if anexo is None:
        return None
    return {"id": anexo.id, "nombre": anexo.nombre}


def serializar(fila: Convocatoria, dia: date | None = None) -> dict:
    datos = {
        "id": fila.id,
        "titulo": fila.titulo,
        "texto": fila.texto,
        "vigencia_inicio": fila.vigencia_inicio.isoformat(),
        "vigencia_fin": fila.vigencia_fin.isoformat(),
        "tipo": fila.tipo,
        "estado": fila.estado,
        "tiene_pdf": bool(fila.ruta_pdf),
        "tiene_reglas": bool(fila.ruta_reglas),
        "programas": [
            {"clave": item.programa, "nombre": programa_de(item.programa).nombre}
            for item in fila.programas
        ],
        "documentos": [documento.nombre for documento in fila.documentos],
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "creado_por": fila.creado_por,
        "modificado_en": fila.modificado_en.isoformat() if fila.modificado_en else None,
        "modificado_por": fila.modificado_por,
        "anexos": [
            {
                "id": anexo.id,
                "nombre": anexo.nombre,
                "tipo": anexo.tipo,
                "programa": anexo.programa,
                "nombre_programa": programa_de(anexo.programa).nombre if anexo.programa else None,
            }
            for anexo in fila.anexos
            if anexo.tipo == "material"
        ],
        "resultado": _resultado(fila),
        "listas": listar_versiones(archivos.leer_listas(fila.id)),
    }
    if dia is not None:
        datos["lectura"] = lectura(fila.estado, fila.vigencia_inicio, fila.vigencia_fin, dia)
    return datos
