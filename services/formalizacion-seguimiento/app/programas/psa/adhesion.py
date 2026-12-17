from app.general.adhesion import ConsultaAdhesion, PoliticaAdhesion


def nota(_fila: ConsultaAdhesion) -> str:
    return ' El pago es con cheque nominativo.'


ADHESION = PoliticaAdhesion(
    plazo="Diez días hábiles desde la publicación del {fecha}. En una reasignación, el último día hábil de septiembre de 2026.",
    nota=nota,
    convenio=True,
)
