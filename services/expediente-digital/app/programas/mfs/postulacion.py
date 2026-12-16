from app.general.requisitos import Documento, Postulacion

CERTIFICACIONES = ("fsc_grupal", "fsc_cadena", "fsc_mantenimiento_grupal", "fsc_mantenimiento_cadena", "fsc_ecosistemicos")
DOCUMENTOS = (
    ("oficio_autorizacion", "Oficio de autorización o documento técnico unificado"),
    ("autorizacion_centro", "Autorización de funcionamiento"),
    ("carta_abastecimiento", "Carta de abastecimiento"),
    ("croquis_industria", "Croquis de la industria"),
    ("certificado_fsc", "Certificado FSC vigente"),
)


def solicita_certificacion(datos: dict) -> bool:
    return any(datos.get(clave) == "si" for clave in CERTIFICACIONES)


def documentos(datos: dict) -> tuple[Documento, ...]:
    certificacion = solicita_certificacion(datos)
    resultado = []
    for clave, nombre in DOCUMENTOS:
        obligatorio = certificacion and clave in {"oficio_autorizacion", "certificado_fsc"}
        condicion = "Certificación FSC" if obligatorio else "Modalidad por confirmar"
        resultado.append(Documento(clave, nombre, condicion, obligatorio, pendiente=not obligatorio))
    return tuple(resultado)


TECNICOS = (
    ('etf_maderable', 'Estudio técnico forestal maderable'),
    ('etf_no_maderable', 'Estudio técnico forestal no maderable'),
    ('recursos_no_maderable', 'Recursos no maderables a aprovechar'),
    ('etf_pmf', 'PMF combinado'),
    ('recursos_pmf', 'Recursos PMF a aprovechar'),
    ('etf_uma', 'Unidades para la Conservación de la Vida Silvestre'),
    ('recursos_uma', 'Recursos UMA a aprovechar'),
    ('etf_dtu', 'Documento Técnico Unificado'),
    ('etf_informe', 'Informe preventivo'),
    ('recursos_informe', 'Recursos del informe a aprovechar'),
    ('prestador_nombre', 'Prestador de servicios forestales'),
    ('registro_libro', 'Registro Forestal Nacional: libro'),
    ('registro_tipo', 'Registro Forestal Nacional: tipo'),
    ('registro_volumen', 'Registro Forestal Nacional: volumen'),
    ('registro_numero', 'Registro Forestal Nacional: número'),
    ('registro_anio', 'Registro Forestal Nacional: año'),
    ('prestador_domicilio', 'Domicilio del prestador'),
    ('prestador_telefono', 'Teléfono del prestador'),
    ('prestador_correo', 'Correo del prestador'),
    ('fsc_grupal', 'Certificación FSC de manejo forestal grupal'),
    ('fsc_cadena', 'Certificación FSC de cadena de custodia'),
    ('fsc_mantenimiento_grupal', 'Mantenimiento FSC de manejo grupal'),
    ('fsc_mantenimiento_cadena', 'Mantenimiento FSC de cadena de custodia'),
    ('fsc_ecosistemicos', 'Declaración de servicios ecosistémicos'),
)

POSTULACION = Postulacion(
    marcas=('etf_dtu', 'etf_informe', 'etf_maderable', 'etf_no_maderable', 'etf_pmf', 'etf_uma', 'fsc_cadena', 'fsc_ecosistemicos', 'fsc_grupal', 'fsc_mantenimiento_cadena', 'fsc_mantenimiento_grupal'),
    dependencias=(('recursos_no_maderable', 'etf_no_maderable'), ('recursos_pmf', 'etf_pmf'), ('recursos_uma', 'etf_uma'), ('recursos_informe', 'etf_informe')),
    titulo_501="FO-PB-501 B. Manejo Forestal Sustentable",
    tecnicos=TECNICOS,
    nombre="Manejo Forestal Sustentable",
    campo=None,
    adicionales=documentos,
    variante_501="B",
)
