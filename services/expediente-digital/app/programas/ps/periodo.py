from app.general.periodo import Periodo
from app.programas.ps.postulacion import solo_navidad

DELEGACION = (
    ('verificacion', 'verificacion_campo', 'Documento de verificación en campo'),
)


def completo(clases: set[str], hay_cierre: bool) -> bool:
    return DELEGACION[0][1] in clases


PERIODO = Periodo(
    completo=completo,
    delegacion=DELEGACION,
    metas=('metas', 'metas_compromisos', 'Compromisos'),
    aviso=True,
    planta=True,
    solo_navidad=solo_navidad,
)
