from decimal import Decimal
from functools import partial

from app.general.errores import DatoInvalido
from app.general.visita import Tramos, Visita, numero, opcion, porcentaje, texto

def comprobar(fila, resultado, finalizado):
    """Las dos cuencas no pasan de 100 %. El volumen pide las tres lecturas juntas."""
    del fila, finalizado
    alta, media = resultado.get("cuenca_alta"), resultado.get("cuenca_media")
    if (alta is None) != (media is None):
        raise DatoInvalido("Indica la cuenca alta y la cuenca media o baja. Entre las dos no pasan de 100 %")
    if alta is not None and Decimal(alta) + Decimal(media) > 100:
        raise DatoInvalido("La cuenca alta y la cuenca media o baja no pueden sumar más de 100 %")
    lecturas = ("lluvia", "infiltracion", "pendiente")
    if any(resultado.get(clave) is not None for clave in lecturas) and any(resultado.get(clave) is None for clave in lecturas):
        raise DatoInvalido("La lluvia, la infiltración y la pendiente se anotan juntas. El metro cúbico no se escribe")


FORMACIONES = ("semiarida", "templado", "tropical")
CAMPOS_LISTA = (
    "psa_formaciones",
    "zona_forestal",
    "cobertura_forestal",
    "clase_agua",
    "incendio",
    "tala",
    "plagas",
    "cambio_suelo",
)

VISITA = Visita(
    declaracion=("superficie_estatal",),
    parametros=(
        *CAMPOS_LISTA,
        "cuenca_alta",
        "cuenca_media",
        "lluvia",
        "infiltracion",
        "pendiente",
        *(f"psa_{k}_cobertura" for k in FORMACIONES),
    ),
    campos={
        "cambio_suelo": opcion,
        "clase_agua": partial(opcion, opciones=("intermitente", "ninguno", "permanente")),
        "cobertura_forestal": porcentaje,
        "cuenca_alta": porcentaje,
        "cuenca_media": porcentaje,
        "cuerpo_agua": opcion,
        "incendio": opcion,
        "infiltracion": partial(numero, maximo=1000),
        "lluvia": partial(numero, maximo=5000),
        "pendiente": porcentaje,
        "plagas": opcion,
        "tala": opcion,
        "tipo_cuerpo_agua": texto,
        "zona_forestal": texto,
    },
    campos_lista=CAMPOS_LISTA,
    tramos=Tramos(
        campo_lista=lambda formacion: ("cobertura", f"psa_{formacion}_cobertura"),
        agrupar_en="psa_formaciones",
        conceptos=FORMACIONES,
        medidas=(("cobertura", 100),),
    ),
    comprobar=comprobar,
)
