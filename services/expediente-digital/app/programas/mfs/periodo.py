from app.general.periodo import Periodo

INFORME = (
    ('entregable', 'entregable_manejo', 'Bitácora para la autorización, o la autorización. En certificación, la solicitud de auditoría o el plan de auditoría'),
)


def completo(clases: set[str], hay_cierre: bool) -> bool:
    return bool(clases & {INFORME[0][1], "bitacora_auditoria", "informe_final"})


PERIODO = Periodo(
    completo=completo,
    informe=INFORME,
    metas=('metas', 'contrato_asesor', 'Contrato con el asesor o la certificadora'),
    adhesion=('asesor', 'contrato_asesor', 'Contrato con el asesor o la certificadora'),
)
