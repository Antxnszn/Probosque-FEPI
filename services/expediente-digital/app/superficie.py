"""Comparación informativa de la superficie solicitada y comprobada."""

from decimal import Decimal, InvalidOperation
import math


def numero_superficie(valor):
    if valor is None or isinstance(valor, bool) or not str(valor).strip():
        return None
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, ValueError):
        return None
    if not numero.is_finite() or numero < 0:
        return None
    representable = float(numero)
    return numero if math.isfinite(representable) and (numero == 0 or representable > 0) else None


def superficie_declarada(fila):
    datos = fila.datos_tecnicos or {}
    if fila.programa == "MFS":
        return None, None
    clave = {"CC": "superficie_total", "RHF": "superficie_total", "PSA": "superficie_estatal"}.get(fila.programa)
    if fila.programa == "PS":
        # Navidad se distingue únicamente cuando no se declararon otros conceptos.
        navidad = numero_superficie(datos.get("superficie_navidad"))
        otros = ["superficie_total", "comercial", "maderable", "navideno", "agave", "celulosico", "dendroenergeticos", "follaje", "biocombustible", "agroforestal", "otros", "mantenimiento_2023", "mantenimiento_2024", "mantenimiento_2025"]
        activos = any((numero_superficie(datos.get(c)) or Decimal(0)) > 0 for c in otros)
        if navidad is not None and navidad > 0 and activos:
            return None, None
        clave = "superficie_navidad" if navidad is not None and navidad > 0 else "superficie_total"
    return (clave, numero_superficie(datos.get(clave))) if clave else (None, None)


_SIN_CAMBIO = object()


def limite_superficie(fila, comprobada=None):
    """Devuelve el motivo de rechazo, o None si la superficie cabe en la regla escrita del programa."""
    programa = getattr(fila, "programa", None)
    if programa == "CC" and comprobada is not None and (comprobada < 1 or comprobada > 200):
        return "Capturando Carbono admite de 1 a 200 ha"
    if programa == "RHF":
        predio = numero_superficie(getattr(fila, "superficie_ha", None))
        if predio is not None and predio < Decimal("0.5"):
            return "Restauración pide un predio de al menos 0.5 ha"
        if comprobada is not None and comprobada < Decimal("0.25"):
            return "En Restauración un polígono no puede ser menor de 0.25 ha"
    return None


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
