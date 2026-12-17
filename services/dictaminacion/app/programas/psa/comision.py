"""Integración de la Comisión de Verificación Técnica en PSAHEM.

Reglamento Interno del Comité Técnico del FIPASAHEM, artículo 33: dos
representantes de PROBOSQUE, uno de la CONAFOR y uno de la Comisión del Agua
del Estado de México.
"""

from app.general.comision import ASIENTOS, FUNDAMENTO, NOTA, Politica

COMISION = Politica(asientos=ASIENTOS, fundamento=FUNDAMENTO, nota=NOTA)
