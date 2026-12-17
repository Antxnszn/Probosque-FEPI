"""Conceptos de establecimiento, mantenimiento y plantación navideña."""

from app.general.numeros import numero
from app.general.parametros import (
    ANIOS,
    Contexto,
    Parametro,
    estado,
    fila,
    marca,
    medida,
    pendiente,
)

TIPOS = (
    "maderable",
    "navideno",
    "agave",
    "celulosico",
    "dendroenergeticos",
    "follaje",
    "biocombustible",
    "agroforestal",
    "otros",
)


def _anp(ctx: Contexto) -> Parametro:
    anp = ctx.medicion.get("area_natural")
    pino = ctx.medicion.get("pinus_patula")
    titulo = "Pinus patula en ANP federal"
    umbral = "En un ANP federal no se establece Pinus patula"
    if anp not in ("si", "no") or pino not in ("si", "no"):
        return pendiente(titulo, umbral)
    prohibido = anp == pino == "si"
    return fila(
        titulo,
        "ANP federal y Pinus patula" if prohibido else "La prohibición no aplica",
        umbral,
        estado(not prohibido),
    )


def _poligonos(ctx: Contexto, ha: float) -> Parametro:
    titulo = "Polígonos del concepto I"
    valor = numero(ctx.medicion.get("numero_poligonos"))
    if ctx.tipo in {"nucleo_agrario", "persona_juridica"}:
        return medida(
            titulo,
            valor,
            "polígonos",
            "El tope no aplica a núcleos, sociedades, asociaciones u organizaciones",
            lambda n: True,
            "no_aplica",
        )
    tope = 2 if ha <= 1 else 5
    return medida(
        titulo, valor, "polígonos", "En 1 ha, máximo 2. En más de 1 ha, máximo 5", lambda n: n <= tope
    )


def _condicion(ctx: Contexto) -> Parametro:
    venta = ctx.medicion.get("comercializacion")
    siniestro = ctx.medicion.get("siniestro")
    titulo = "Condición de la navideña"
    umbral = "Debe estar en comercialización o haber tenido un siniestro que baje la densidad"
    if venta not in ("si", "no") or siniestro not in ("si", "no"):
        return pendiente(titulo, umbral)
    texto = (
        "En comercialización"
        if venta == "si"
        else "Con siniestro"
        if siniestro == "si"
        else "Sin comercialización y sin siniestro"
    )
    return fila(titulo, texto, umbral, estado("si" in (venta, siniestro)))


def _especie(ctx: Contexto) -> Parametro:
    titulo = "Especie navideña"
    umbral = "Preferentes: Abies religiosa, Pseudotsuga y Pinus ayacahuite"
    especie = ctx.medicion.get("especies", "").strip()
    if not especie:
        return pendiente(titulo, umbral)
    preferente = any(v in especie.lower() for v in ("abies religiosa", "pseudotsuga", "ayacahuite"))
    return fila(
        titulo,
        especie,
        umbral,
        "cumple" if preferente else "registra",
        "Preferente" if preferente else "No es preferente",
    )


def evaluar(ctx: Contexto) -> list[Parametro]:
    comercial = ctx.superficie("comercial")
    primero = comercial if comercial > 0 else ctx.suma(TIPOS)
    segundo = ctx.suma(f"mantenimiento_{anio}" for anio in ANIOS)
    navidad = ctx.superficie("superficie_navidad")
    filas = []
    if primero > 0:
        filas.extend(
            [
                medida("Superficie del concepto I", primero, "ha", "De 1 a 150 ha", lambda n: 1 <= n <= 150),
                _poligonos(ctx, primero),
                marca(
                    "Preparación del terreno",
                    ctx.medicion.get("preparacion_terreno"),
                    "Si se prepara el terreno del concepto I, debe hacerse antes de establecer la plantación",
                ),
                _anp(ctx),
            ]
        )
    if segundo > 0:
        filas.append(
            medida("Superficie del concepto II", segundo, "ha", "De 0.5 a 150 ha", lambda n: 0.5 <= n <= 150)
        )
        for anio, ha in ctx.anios("mantenimiento"):
            titulo = f"Sobrevivencia del mantenimiento {anio} ({ha} ha)"
            filas.append(medida(titulo, ctx.sobrevivencia("ps", anio), "%", "Mínimo 50 %", lambda n: n >= 50))
    if navidad > 0:
        filas.extend(
            [
                medida(
                    "Superficie navideña",
                    navidad,
                    "ha",
                    "Mínimo 0.5 ha. Este concepto no paga recurso económico",
                    lambda n: n >= 0.5,
                ),
                _condicion(ctx),
                _especie(ctx),
            ]
        )
    return filas or [
        fila(
            "Conceptos de la solicitud",
            "Sin hectáreas de plantación",
            "La visita revisa el concepto que ya trae la solicitud",
            "no_aplica",
        )
    ]
