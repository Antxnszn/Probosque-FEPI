from app.general.periodo import Periodo

INFORME = (
    ('informe', 'informe_actividades', 'Informe final de actividades'),
    ('facturas', 'informe_facturas', 'Comprobación de gastos del 60 %'),
    ('listas_raya', 'informe_listas', 'Listas de raya'),
    ('fotografias', 'informe_fotografias', 'Fotografías del avance'),
)


def completo(clases: set[str], hay_cierre: bool) -> bool:
    return hay_cierre and all(clase in clases for _, clase, _ in INFORME)


PERIODO = Periodo(
    completo=completo,
    informe=INFORME,
    metas=('metas', 'metas_520_a', 'FO-PB-520 A'),
    adhesion=('metas', 'metas_520_a', 'FO-PB-520 A. Aplicación de los recursos asignados al pago por servicios ambientales hidrológicos del Estado de México'),
    marca_visita=True,
    fiduciaria=True,
)
