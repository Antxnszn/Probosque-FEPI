"""Parámetros observados en la visita, sin atribuir un aval de la Comisión."""

from app.general.numeros import cantidad, numero
from app.general.parametros import (
    Contexto,
    Parametro,
    estado,
    fila,
    incendio,
    marca,
    medida,
    pendiente,
)
from app.programas.psa.priorizacion import AGUA, DANOS, FORMACIONES, PREFERENCIA
from app.programas.psa.volumen import fila_volumen

# Límites de participación de superficiePsa. La cuota de una ministración pertenece a Formalización.
ALTA = {True: 450, False: 400}
MEDIA = 300
FORMACION = "De 50 a 100 % en bosque templado. En tropical o semiárida, de 40 a 100 %"
CUENCA = (
    "Cada parte va de 0 a 100 % y entre las dos no pasan de 100 %. Si una supera 50 %, esa prioridad domina"
)
NOMBRES_AGUA = {
    "permanente": "Río o arroyo permanente",
    "intermitente": "Presa, lago, laguna, bordo o corriente intermitente",
    "ninguno": "Ninguno",
}


def _cobertura(ctx: Contexto, clave: str) -> Parametro:
    visita = ctx.medicion
    texto, minimo, _ = FORMACIONES[clave]
    if clave == "tropical":
        texto = "bosque tropical caducifolio"
    previa = visita.get("cobertura_forestal") if visita.get("zona_forestal") == clave else None
    valor = numero(visita.get(f"psa_{clave}_cobertura", previa))
    return medida(
        f"Cobertura en {texto}", valor, "%", f"De {minimo} a 100 % en {texto}", lambda n: minimo <= n <= 100
    )


def _superficie(ctx: Contexto, alta: float | None, media: float | None, prioridad: int) -> Parametro:
    ha = ctx.declarado("superficie_estatal")
    minimo = PREFERENCIA.minimo
    lugar_alta = "en cuenca alta con certificado" if ctx.certificado else "en cuenca alta"
    tope_alta = ALTA[ctx.certificado]
    if not prioridad:
        umbral = (
            f"Mínimo {minimo} ha. {tope_alta} ha {lugar_alta} o {MEDIA} ha en cuenca media o baja "
            "solo si esa parte del campo supera 50 %"
        )
        if ha is None or alta is None or media is None:
            return pendiente("Superficie", umbral)
        texto = f"{cantidad(ha)} ha. Cuenca alta {cantidad(alta)} %. Cuenca media o baja {cantidad(media)} %"
        return fila("Superficie", texto, umbral, estado(ha >= minimo))
    if prioridad == 1:
        tope, donde, parte = tope_alta, lugar_alta, alta
    else:
        tope, donde, parte = MEDIA, "en cuenca media o baja", media
    umbral = f"Mínimo {minimo} ha. Máximo {tope} ha {donde}, porque el campo marca {cantidad(parte)} %"
    if ha is None:
        return pendiente("Superficie", umbral)
    return fila(
        "Superficie",
        f"{cantidad(ha)} ha, con {cantidad(parte)} % {donde}",
        umbral,
        estado(minimo <= ha <= tope),
    )


def _cuenca(alta: float | None, media: float | None, prioridad: int) -> Parametro:
    if alta is None or media is None:
        return pendiente("Cuenca", CUENCA)
    texto = f"{cantidad(alta)} % alta y {cantidad(media)} % media o baja"
    if min(alta, media) < 0 or alta + media > 100:
        return fila("Cuenca", texto, CUENCA, "no_cumple")
    etiqueta = ("Sin parte dominante", "Prioridad 1, cuenca alta", "Prioridad 2, cuenca media o baja")[
        prioridad
    ]
    return fila("Cuenca", texto, CUENCA, "prioridad" if prioridad else "registra", etiqueta)


def _agua(clase: str) -> Parametro:
    umbral = (
        f"No excluye. Río permanente suma {AGUA['permanente'][0]}, "
        f"cuerpo o corriente intermitente suma {AGUA['intermitente'][0]}, ninguno suma {AGUA['ninguno'][0]}"
    )
    nombre = NOMBRES_AGUA.get(clase)
    return (
        fila("Cuerpo de agua", nombre, umbral, "registra") if nombre else pendiente("Cuerpo de agua", umbral)
    )


def evaluar(ctx: Contexto) -> list[Parametro]:
    visita = ctx.medicion
    filas = [_cobertura(ctx, zona) for zona in ctx.seleccion("psa_formaciones", FORMACIONES)]
    if not filas:
        filas.append(pendiente("Formación forestal", FORMACION))
    alta, media = numero(visita.get("cuenca_alta")), numero(visita.get("cuenca_media"))
    prioridad = next((i for i, n in enumerate((alta, media), 1) if n is not None and 50 < n <= 100), 0)
    filas.extend([_superficie(ctx, alta, media, prioridad), _cuenca(alta, media, prioridad), incendio(ctx)])
    for clave, titulo, nombre in (
        ("tala", "Tala clandestina", "tala"),
        ("plagas", "Plagas o enfermedades", "plaga"),
    ):
        puntos = DANOS[clave]
        umbral = (
            f"No excluye. Sin {nombre} suma {puntos['no'][0]} puntos y con {nombre} suma {puntos['si'][0]}"
        )
        filas.append(marca(titulo, visita.get(clave), umbral))
    filas.append(
        marca(
            "Cambio de uso de suelo",
            visita.get("cambio_suelo"),
            "No excluye. Sirve para priorizar, junto con el análisis cartográfico",
        )
    )
    filas.append(_agua(visita.get("clase_agua", "")))
    for clave, titulo, unidad in (
        ("lluvia", "Lluvia del periodo", "mm"),
        ("infiltracion", "Infiltración del suelo", "mm/h"),
    ):
        filas.append(
            medida(
                titulo,
                numero(visita.get(clave)),
                unidad,
                "Alimenta el volumen infiltrado. No se escribe el metro cúbico",
                lambda n: n >= 0,
                "registra",
            )
        )
    filas.append(
        medida(
            "Pendiente",
            numero(visita.get("pendiente")),
            "%",
            "De 0 a 100 %. Alimenta el volumen infiltrado",
            lambda n: 0 <= n <= 100,
            "registra",
        )
    )
    filas.append(fila_volumen(ctx))
    return filas
