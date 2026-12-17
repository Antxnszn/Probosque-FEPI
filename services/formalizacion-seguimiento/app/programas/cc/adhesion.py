from app.general.adhesion import ConsultaAdhesion, PoliticaAdhesion
from app.programas.cc.ministraciones import pago_unico


def nota(fila: ConsultaAdhesion) -> str:
    if fila.hectareas is None:
        return ""
    if pago_unico(fila.hectareas):
        return ' La superficie asignada es de hasta 5 ha: el pago es del 100 % después de la firma.'
    return ' La superficie asignada es mayor a 5 ha: el primer pago es del 70 % y el resto queda después del cumplimiento.'


ADHESION = PoliticaAdhesion(
    plazo="Diez días hábiles desde la publicación del {fecha}.",
    nota=nota,
)
