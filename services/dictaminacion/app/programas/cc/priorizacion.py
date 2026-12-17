from app.general.priorizacion import Candidatura, Lugar, Preferencia


def lugar(fila: Candidatura) -> Lugar:
    datos = fila.cantidades
    if datos.get("reforestacion", 0) > 0:
        orden = 2
        concepto = "pide reforestación, que las reglas ponen delante de la plantación"
    elif datos.get("maderable", 0) > 0 or datos.get("navideno", 0) > 0:
        orden = 1
        concepto = "pide plantación maderable o navideña"
    else:
        orden = 0
        concepto = "no trae hectáreas de reforestación ni de plantación"
    return Lugar(
        (orden, fila.rango),
        (
            f"Regla 8.1.2: {concepto}; {fila.texto_grupo}. El apoyo de años anteriores, el riesgo de deforestación, "
            "la tala, el área natural, la cuenca y la zona urbana no están en el expediente. Si empatan, gana quien envió primero."
        ),
        orden,
    )


PREFERENCIA = Preferencia(lugar, minimo=1)
