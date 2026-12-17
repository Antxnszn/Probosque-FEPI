"""Resumen de las piezas del expediente para las bandejas de la API.

Combina el estado documental con las políticas del programa. No accede a la
base de datos ni decide permisos.
"""

from app.general.periodo import en_periodo
from app.general.reintegro import pieza as pieza_reintegro
from app.programas.periodo import es_navidad, paquete_listo, periodo_de


def dato_reintegro(fila) -> dict | None:
    caso = fila.reintegro
    if caso is None:
        return None
    return pieza_reintegro(caso, fila)


def resumen_expediente(fila) -> dict:
    politica = periodo_de(fila.programa)
    por_clase = {documento.clase: documento for documento in fila.documentos}
    visitas = sorted(fila.visitas, key=lambda visita: (visita.fecha, visita.id))
    return {
        "abierto": en_periodo(fila),
        "aviso": fila.aviso_termino.isoformat() if fila.aviso_termino else "",
        "pide_aviso": politica.aviso,
        "marca_visita": politica.marca_visita,
        "navidad": es_navidad(fila),
        "visitas": [
            {
                "id": visita.id,
                "fecha": visita.fecha.isoformat(),
                "documento_id": visita.documento_id,
                "cierre": visita.cierre,
                "resultado": visita.resultado or "",
                "superficie_acreditada": visita.superficie_acreditada,
                "medicion": visita.medicion or {},
            }
            for visita in visitas
        ],
        "archivos_persona": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in politica.informe
        ],
        "archivos_delegacion": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in politica.delegacion
        ],
        "paquete": paquete_listo(fila),
        "marca": fila.informe_marca or "",
        "reintegro": dato_reintegro(fila),
    }
