from app.general.numeros import numero
from app.general.priorizacion import Candidatura, Lugar, Preferencia

FORMACIONES = {
    "templado": ("bosque templado", 50, 8),
    "tropical": ("bosque tropical", 40, 5),
    "semiarida": ("vegetación semiárida", 40, 3),
}
AGUA = {
    "permanente": (10, "río permanente 10", 1),
    "corriente": (10, "corriente 10", 1),
    "intermitente": (7, "agua intermitente 7", 0),
    "ninguno": (5, "sin cuerpo de agua 5", 0),
}
DANOS = {
    "tala": {"no": (8, "sin tala 8"), "si": (5, "con tala 5")},
    "plagas": {"no": (5, "sin plaga 5"), "si": (3, "con plaga 3")},
}


def cobertura(visita: dict[str, str]) -> tuple[int, str, int]:
    zona = visita.get("zona_forestal", "")
    formaciones = visita.get("psa_formaciones") or (zona if zona in FORMACIONES else "")
    mejor = -1
    puntos = 0
    texto = ""
    for clave in (v.strip() for v in formaciones.split(",") if v.strip()):
        nombre, minimo, valor = FORMACIONES.get(clave, (clave, 40, 0))
        historica = visita.get("cobertura_forestal") if zona == clave else None
        medida = numero(visita.get(f"psa_{clave}_cobertura", historica))
        if medida is not None and minimo <= medida <= 100 and medida > mejor:
            mejor = medida
            puntos = valor
            texto = f"cobertura de {nombre} {puntos}"
    return puntos, texto, int(mejor >= 75)


def lugar(fila: Candidatura) -> Lugar:
    visita = fila.visita
    puntos, descripcion, alta = cobertura(visita)
    partes = [descripcion] if descripcion else []
    for clave, tabla in DANOS.items():
        renglon = tabla.get(visita.get(clave))
        if renglon:
            puntos += renglon[0]
            partes.append(renglon[1])
    agua, texto, rio = AGUA.get(visita.get("clase_agua"), (0, "", 0))
    if texto:
        puntos += agua
        partes.append(texto)
    if fila.grupo.strip():
        mujer = "mujeres_pueblos_indigenas" in fila.grupos
        puntos += 5 if mujer else 3
        partes.append("mujer o indígena 5" if mujer else "sin ese grupo 3")
    puntos += 14 if fila.tiene_certificado else 5
    partes.append("certificado 14" if fila.tiene_certificado else "sin certificado 5")
    dano = sum(visita.get(k) == "no" for k in ("incendio", "tala", "plagas"))
    cambio = int(visita.get("cambio_suelo") == "si")
    if fila.puntuacion is not None:
        orden = fila.puntuacion
        explicacion = (
            f"{orden} puntos de gabinete guardados en el dictamen. La visita suma {puntos}: {', '.join(partes)}. "
            "Si empatan, se usan el río, la cobertura, el cambio de uso, el menor daño y el grupo."
        )
    else:
        orden = puntos
        explicacion = (
            f"{puntos} puntos de la tabla publicada que ya están en la visita: {', '.join(partes)}. Área natural, "
            "índice de deforestación, acuífero, apoyo anterior y otro pago se califican en gabinete y no suman aquí. "
            "Si empatan los puntos, se usan el río, la cobertura de 75 a 100 %, el cambio de uso, el menor daño y el grupo. "
            "Después gana quien envió primero."
        )
    return Lugar((orden, rio, alta, cambio, dano, fila.rango), explicacion, orden)


PREFERENCIA = Preferencia(lugar, minimo=20)
