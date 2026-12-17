from app.general.comite import Comite, VOZ_COMUN

VOTOS = (
    ('presidencia', 'Presidencia'),
    ('secretaria', 'Secretaría técnica'),
    ('conafor', 'CONAFOR'),
    ('semarnat', 'SEMARNAT'),
    ('chapingo', 'Universidad Autónoma Chapingo'),
    ('colegio', 'Colegio de Profesionistas Forestales'),
    ('ampf', 'Asociación Mexicana de Profesionales Forestales'),
    ('pmc', 'Programa Mexicano del Carbono'),
    ('ejidos', 'Ejidos, comunes y productores forestales'),
)
COMITE = Comite(votos=VOTOS, voz=VOZ_COMUN)
