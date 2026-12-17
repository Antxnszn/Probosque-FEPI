from app.general.periodo import Periodo

INFORME = (
    ('fo_pb_509_a', 'informe_509', 'FO-PB-509-A'),
)

ANEXO = ('metas', 'metas_520_b', 'FO-PB-520-B. Propuesta de actividades que permitan mantener o incrementar los almacenes de carbono')


def completo(clases: set[str], hay_cierre: bool) -> bool:
    return INFORME[0][1] in clases or hay_cierre


PERIODO = Periodo(
    completo=completo,
    informe=INFORME,
    metas=ANEXO,
    adhesion=ANEXO,
    aviso=True,
    marca_visita=True,
)
