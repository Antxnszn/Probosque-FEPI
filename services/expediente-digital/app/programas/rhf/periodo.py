from app.general.periodo import Periodo

DELEGACION = (
    ('formato', 'formato_conclusion', 'Formato de verificación de conclusión'),
)


def completo(clases: set[str], hay_cierre: bool) -> bool:
    return DELEGACION[0][1] in clases


PERIODO = Periodo(
    completo=completo,
    delegacion=DELEGACION,
    aviso=True,
    ajuste_proyecto=True,
    planta=True,
)
