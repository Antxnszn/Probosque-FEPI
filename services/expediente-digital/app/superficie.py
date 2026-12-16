"""Comparación informativa de la superficie solicitada y comprobada."""

from app.general.superficie import numero_superficie
from app.programas.postulacion import postulacion_de


def superficie_declarada(fila):
    datos = fila.datos_tecnicos or {}
    clave = postulacion_de(fila.programa).campo_declarado(datos)
    return (clave, numero_superficie(datos.get(clave))) if clave else (None, None)


_SIN_CAMBIO = object()


def limite_superficie(fila, comprobada=None):
    limitar = postulacion_de(fila.programa).limitar
    return limitar(numero_superficie(getattr(fila, "superficie_ha", None)), comprobada) if limitar else None


def resumen_superficie(fila, comprobada_nueva=_SIN_CAMBIO):
    registro = fila.validacion_superficie or {}
    clave, declarada_actual = superficie_declarada(fila)
    declarada = declarada_actual
    comprobada = numero_superficie(registro.get("comprobada") if comprobada_nueva is _SIN_CAMBIO else comprobada_nueva)
    diferencia = abs(declarada - comprobada) if declarada is not None and comprobada is not None else None
    porcentaje = diferencia / declarada * 100 if diferencia is not None and declarada > 0 else None
    variacion = comprobada - declarada if diferencia is not None else None
    variacion_porcentual = variacion / declarada * 100 if variacion is not None and declarada > 0 else None
    resultado = ("no_comparable" if declarada is None else "pendiente" if comprobada is None
                 else "coincidente" if declarada == comprobada else "deficit" if comprobada < declarada else "excedente")
    return {
        "campo_declarado": clave,
        "declarada": str(declarada) if declarada is not None else None,
        "geografica": registro.get("geografica_inicial") if "geografica_inicial" in registro else (str(fila.superficie_ha) if fila.wkt and numero_superficie(fila.superficie_ha) is not None else None),
        "comprobada": str(comprobada) if comprobada is not None else None,
        "diferencia": str(diferencia) if diferencia is not None else None,
        "porcentaje": str(porcentaje) if porcentaje is not None else None,
        "variacion": str(variacion) if variacion is not None else None,
        "variacion_porcentual": str(variacion_porcentual) if variacion_porcentual is not None else None,
        "resultado": resultado,
        "observaciones": registro.get("observaciones", "") if registro else "",
        "responsable_id": registro.get("responsable_id") if registro else None,
        "fecha_validacion": registro.get("fecha_validacion") if registro else None,
        "historial": registro.get("historial", []),
    }
