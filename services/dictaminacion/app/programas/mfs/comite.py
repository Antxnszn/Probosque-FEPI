from app.general.comite import VOZ_COMUN, Comite

VOTOS = (
    ("presidencia", "Presidencia"),
    ("secretaria", "Secretaría técnica"),
    ("conafor", "CONAFOR"),
    ("semarnat", "SEMARNAT"),
    ("colegio", "Colegio de Profesionistas Forestales"),
    ("ampf", "Asociación Mexicana de Profesionales Forestales"),
    ("ejidos", "Ejidos, comunes y productores forestales"),
    ("camara", "Cámara Nacional de la Industria Maderera"),
    ("uaemex", "Universidad Autónoma del Estado de México"),
)
VOZ = (*VOZ_COMUN[:3], ("proteccion", "Dirección de Protección Forestal"), *VOZ_COMUN[3:])
COMITE = Comite(votos=VOTOS, voz=VOZ, audiencia=True, organo="Comité de Manejo Forestal Sustentable")
