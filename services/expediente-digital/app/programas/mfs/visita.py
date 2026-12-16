from app.general.visita import Visita, opcion


VISITA = Visita(
    campos={
        "compatibilidad_area": opcion,
        "masa_arbolada": opcion,
        "sobreposicion": opcion,
    },
    gabinete=True,
)
