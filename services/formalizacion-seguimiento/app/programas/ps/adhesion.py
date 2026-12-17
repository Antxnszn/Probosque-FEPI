from app.general.adhesion import ConsultaAdhesion, PoliticaAdhesion


def nota(fila: ConsultaAdhesion) -> str:
    return ' El apoyo es planta y asesoría.' if fila.navidad else ""


ADHESION = PoliticaAdhesion(
    plazo="Diez días hábiles desde la publicación de resultados.",
    nota=nota,
    admite_especie=True,
)
