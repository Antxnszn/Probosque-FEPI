from app.general.visita import Visita, opcion
from app.programas.mfs.postulacion import solicita_certificacion

VISITA = Visita(
    parametros=("superficie_arbolada", "anp_federal", "aprovechamiento_permitido", "sobreposicion"),
    certificacion_solicitada=solicita_certificacion,
    campos={
        "compatibilidad_area": opcion,
        "masa_arbolada": opcion,
        "sobreposicion": opcion,
    },
    gabinete=True,
)
