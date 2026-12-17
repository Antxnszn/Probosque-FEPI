"""Indicadores de restauración por modalidad y año de preservación."""

import re

from app.general.numeros import cantidad, numero
from app.general.parametros import Contexto, Parametro, fila, marca, medida, pendiente
from app.programas.rhf.planta import filas_planta

ZONAS = {"templada": ("templada", 70), "calida": ("cálida", 40)}


def _preservacion(ctx: Contexto, anio: str, hectareas: str) -> Parametro:
    titulo = f"Sobrevivencia de la preservación {anio} ({hectareas} ha)"
    zona = ctx.medicion.get(f"rhf_{anio}_zona", ctx.medicion.get("zona_climatica", ""))
    if zona not in ZONAS:
        return pendiente(titulo, "Mínimo 70 % en zona templada y 40 % en zona cálida")
    nombre, minimo = ZONAS[zona]
    return medida(
        titulo,
        ctx.sobrevivencia("rhf", anio),
        "%",
        f"Mínimo {minimo} % en zona {nombre}",
        lambda n: n >= minimo,
    )


def evaluar(ctx: Contexto) -> list[Parametro]:
    limites = ctx.limites
    if limites is None:
        raise ValueError("Faltan los límites de superficie del expediente")
    visita = ctx.medicion
    filas = [
        medida(
            "Cobertura arbórea", numero(visita.get("cobertura_copa")), "%", "Máximo 49 %", lambda n: n <= 49
        ),
        marca(
            "Cambio de uso de suelo",
            visita.get("cambio_suelo"),
            "El predio no debe haber pasado de uso forestal a otra actividad",
            excluir=True,
        ),
        medida(
            "Superficie solicitada",
            ctx.declarado("superficie_total"),
            "ha",
            f"Mínimo {cantidad(limites.predio)} ha",
            lambda n: n >= limites.predio,
        ),
    ]
    claves = sorted(
        (k for k in visita if re.fullmatch(r"poligono_[0-9]+", k)), key=lambda k: int(k.split("_")[1])
    )
    for i, clave in enumerate(claves or ["poligono_1"], 1):
        filas.append(
            medida(
                f"Polígono {i}",
                numero(visita.get(clave)),
                "ha",
                f"Cada polígono mínimo {cantidad(limites.poligono)} ha",
                lambda n: n >= limites.poligono,
            )
        )
    if ctx.superficie("modalidad_dos") > 0 or ctx.superficie("bosques_agua") > 0:
        vegetacion = visita.get("tipo_vegetacion", "").strip()
        umbral = "En modalidad dos y Bosques de agua define la planta del diagnóstico"
        filas.append(
            fila("Tipo de vegetación", vegetacion, umbral, "registra")
            if vegetacion
            else pendiente("Tipo de vegetación", umbral)
        )
        zona = visita.get("zona_climatica", "")
        umbral_zona = "Elige la fila de la tabla de planta. No es la zona del año de preservación"
        nombres = {"templada": "Templada", "calida": "Cálida"}
        filas.append(
            fila("Zona climática del predio", nombres[zona], umbral_zona, "registra")
            if zona in nombres
            else pendiente("Zona climática del predio", umbral_zona)
        )
    filas.extend(_preservacion(ctx, anio, ha) for anio, ha in ctx.anios("preservacion"))
    filas.extend(filas_planta(ctx))
    uno = max(0, ctx.superficie("modalidad_uno"))
    filas.append(
        fila(
            "Modalidad uno",
            f"{cantidad(uno)} ha",
            "La visita valida el PTRFI solo cuando se solicita. No hay lista publicada de obras de suelo",
            "registra" if uno else "no_aplica",
            "Se valida el PTRFI" if uno else "No aplica",
        )
    )
    return filas
