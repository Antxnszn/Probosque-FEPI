from functools import partial

from app.general.visita import Tramos, Visita, numero, opcion, porcentaje, texto


VISITA = Visita(
    campos={
        "cambio_suelo": opcion,
        "clase_agua": partial(opcion, opciones=('intermitente', 'ninguno', 'permanente')),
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
    tramos=Tramos(
        conceptos=('semiarida', 'templado', 'tropical'),
        medidas=(('cobertura', 100),),
    ),
)
