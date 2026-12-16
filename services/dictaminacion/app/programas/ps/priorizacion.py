from app.general.priorizacion import Candidatura, Lugar, Preferencia


def lugar(fila: Candidatura) -> Lugar:
    suelo = fila.visita.get("preparacion_terreno") == "si"
    siniestro = fila.visita.get("siniestro") == "si"
    factores = [
        "suelo acondicionado" if suelo else "sin acondicionamiento de suelo",
        fila.texto_grupo,
        "siniestro registrado" if siniestro else "sin siniestro",
    ]
    return Lugar(
        (int(suelo), fila.rango, int(siniestro)),
        (
            f"Regla 8.1.2: {'; '.join(factores)}. La plantación anterior cumplida al 100 % no está en el expediente. "
            "Si empatan, gana quien envió primero."
        ),
    )


PREFERENCIA = Preferencia(lugar, minimo=0.5)
