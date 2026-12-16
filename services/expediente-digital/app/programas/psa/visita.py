from functools import partial

from app.general.visita import Tramos, Visita, numero, opcion, porcentaje, texto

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
)
