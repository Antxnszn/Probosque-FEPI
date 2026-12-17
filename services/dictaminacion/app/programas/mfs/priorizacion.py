from app.general.numeros import cantidad
from app.general.priorizacion import Candidatura, Lugar, Preferencia


def lugar(fila: Candidatura) -> Lugar:
    superficie = fila.hectareas or 0
    if fila.puntuacion is not None:
        return Lugar(
            (fila.puntuacion, superficie, fila.rango),
            (
                f"{fila.puntuacion} puntos de gabinete guardados en el dictamen. Si empatan, gana la mayor superficie factible "
                f"y después {fila.texto_grupo}."
            ),
            fila.puntuacion,
        )
    # El comparador histórico contrasta vectores de distinta longitud. El
    # recorrido completa con cero la posición que falta, sin dar puntos extra.
    return Lugar(
        (superficie, fila.rango),
        (
            "La puntuación de gabinete todavía no está en el dictamen. Con lo capturado, el lugar lo da la mayor superficie "
            f"factible ({cantidad(superficie, redondear=True)} ha) y después {fila.texto_grupo}. Si empatan, gana quien envió primero."
        ),
    )


PREFERENCIA = Preferencia(lugar)
