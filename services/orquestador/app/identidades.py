"""Enriquecimiento de respuestas a partir del directorio local de cuentas."""

from sqlalchemy import select

from app.db import SessionLocal
from app.modelos import Cuenta


def poner_nombres(datos):
    filas = datos if isinstance(datos, list) else [datos] if isinstance(datos, dict) else []
    ids = {
        fila.get(clave)
        for fila in filas
        if isinstance(fila, dict)
        for clave in ("creado_por", "modificado_por", "cuenta_id")
        if fila.get(clave)
    }
    ids.update(
        fila["resolucion"]["usuario_id"]
        for fila in filas
        if isinstance(fila, dict)
        and isinstance(fila.get("resolucion"), dict)
        and fila["resolucion"].get("usuario_id")
    )
    ids.update(
        fila["validacion_superficie"]["responsable_id"]
        for fila in filas
        if isinstance(fila, dict)
        and isinstance(fila.get("validacion_superficie"), dict)
        and fila["validacion_superficie"].get("responsable_id")
    )
    ids.update(
        fila["responsable_id"]
        for fila in filas
        if isinstance(fila, dict) and "fecha_validacion" in fila and fila.get("responsable_id")
    )
    for fila in filas:
        validacion = fila.get("validacion_superficie") if isinstance(fila, dict) else None
        if isinstance(validacion, dict):
            ids.update(
                item["responsable_id"]
                for item in validacion.get("historial", [])
                if item.get("responsable_id")
            )
        if isinstance(fila, dict):
            for campo in ("revision_delegacion", "revision_juridica"):
                for item in fila.get(campo, []) or []:
                    for registro in [item, item.get("borrador") or {}, *(item.get("historial") or [])]:
                        if registro.get("usuario_id"):
                            ids.add(registro["usuario_id"])
    nombres: dict[int, str] = {}
    if ids:
        db = SessionLocal()
        try:
            cuentas = db.scalars(select(Cuenta).where(Cuenta.id.in_(ids))).all()
            nombres = {cuenta.id: cuenta.nombre for cuenta in cuentas}
        finally:
            db.close()
    for fila in filas:
        if not isinstance(fila, dict):
            continue
        if fila.get("cuenta_id"):
            fila["cuenta_nombre"] = nombres.get(fila["cuenta_id"], "")
        if "creado_por" in fila:
            fila["creado_por_nombre"] = nombres.get(fila.get("creado_por") or 0, "")
        if "modificado_por" in fila:
            fila["modificado_por_nombre"] = nombres.get(fila.get("modificado_por") or 0, "")
        resolucion = fila.get("resolucion")
        if isinstance(resolucion, dict) and resolucion.get("usuario_id"):
            resolucion["usuario_nombre"] = nombres.get(resolucion["usuario_id"], "")
        validacion = fila.get("validacion_superficie")
        if isinstance(validacion, dict) and validacion.get("responsable_id"):
            validacion["responsable_nombre"] = nombres.get(validacion["responsable_id"], "")
        if isinstance(validacion, dict):
            for item in validacion.get("historial", []):
                item["responsable_nombre"] = nombres.get(item.get("responsable_id"), "")
        if "fecha_validacion" in fila and fila.get("responsable_id"):
            fila["responsable_nombre"] = nombres.get(fila["responsable_id"], "")
        for campo in ("revision_delegacion", "revision_juridica"):
            for item in fila.get(campo, []) or []:
                for registro in [item, item.get("borrador") or {}, *(item.get("historial") or [])]:
                    if registro.get("usuario_id"):
                        registro["usuario_nombre"] = nombres.get(registro["usuario_id"], "")
    return datos
