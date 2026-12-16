"""Densidad, edad y cobertura por concepto declarado y zona forestal."""

from app.general.numeros import cantidad, numero
from app.general.parametros import (
    Contexto,
    Parametro,
    incendio,
    marca,
    medida,
    pendiente,
)

CONCEPTOS = {
    "maderable": "Plantación maderable",
    "navideno": "Plantación navideña",
    "reforestacion": "Reforestación",
}
# Nombre, densidad mínima y límite exclusivo de cobertura en reforestación.
ZONAS = {
    "templada": ("zona templada", 60, 30),
    "semiarida": ("zona semiárida", 50, 20),
    "tropical": ("bosque tropical caducifolio", 50, 20),
}


def _valor(ctx: Contexto, concepto: str, zona: str, campo: str):
    clave = f"tramo_{concepto}_{zona}_{campo}"
    if clave in ctx.medicion:
        return numero(ctx.medicion[clave])
    if ctx.medicion.get("zona_forestal") != zona:
        return None
    if campo == "cobertura":
        campo = "cobertura_natural" if concepto == "reforestacion" else "cobertura_comercial"
    return numero(ctx.medicion.get(campo))


def _tramo(ctx: Contexto, concepto: str, zona: str, titulo: str) -> list[Parametro]:
    nombre, minima, tope = ZONAS[zona]
    lugar = f"{titulo}, {nombre}"
    densidad = _valor(ctx, concepto, zona, "densidad")
    edad = _valor(ctx, concepto, zona, "edad")
    cobertura = _valor(ctx, concepto, zona, "cobertura")
    restauracion = concepto == "reforestacion"
    umbral = f"Menor que {tope} % en {nombre}" if restauracion else "0 % de bosque natural"
    return [
        medida(
            f"Densidad en {lugar}",
            densidad,
            "%",
            f"Mínimo {minima} % en {nombre}",
            lambda n: minima <= n <= 100,
        ),
        medida(f"Edad en {lugar}", edad, "años", "Mínimo 4 años", lambda n: n >= 4),
        medida(
            f"Cobertura en {lugar}", cobertura, "%", umbral, lambda n: n < tope if restauracion else n == 0
        ),
    ]


def evaluar(ctx: Contexto) -> list[Parametro]:
    filas = []
    for concepto, nombre in CONCEPTOS.items():
        hectareas = ctx.superficie(concepto)
        if hectareas <= 0:
            continue
        titulo = f"{nombre} ({cantidad(hectareas)} ha)"
        zonas = ctx.seleccion(f"tramo_{concepto}_zonas", ZONAS)
        if not zonas:
            filas.append(pendiente(f"Zona en {titulo}", "Templada, semiárida o bosque tropical caducifolio"))
        for zona in zonas:
            filas.extend(_tramo(ctx, concepto, zona, titulo))
    filas.append(incendio(ctx))
    filas.append(
        marca(
            "Otro pago de carbono",
            ctx.medicion.get("compensacion_carbono"),
            "El polígono no debe estar en otro pago por captura de carbono",
            excluir=True,
        )
    )
    return filas
