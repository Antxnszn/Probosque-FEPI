from app.general.requisitos import Documento, Postulacion, positivo
from app.general.superficie import numero_superficie

CAMPOS_DINERO_PS = (
    "superficie_total", "comercial", "maderable", "navideno", "agave", "celulosico",
    "dendroenergeticos", "follaje", "biocombustible", "agroforestal", "otros",
    "mantenimiento_2023", "mantenimiento_2024", "mantenimiento_2025",
)


def _medida(valor) -> float:
    texto = str(valor or "").strip().replace(",", "")
    if not texto:
        return 0
    try:
        return float(texto)
    except ValueError:
        return 0


def solo_navidad(datos: dict) -> bool:
    navidad = _medida(datos.get("superficie_navidad")) > 0 or bool(str(datos.get("anio_establecimiento") or "").strip())
    return navidad and all(_medida(datos.get(clave)) <= 0 for clave in CAMPOS_DINERO_PS)


def campo_declarado(datos: dict) -> str | None:
    # La comparación usa solo superficies. La exención bancaria también consulta el año.
    navidad = numero_superficie(datos.get("superficie_navidad"))
    if navidad is None or navidad <= 0:
        return "superficie_total"
    if any((numero_superficie(datos.get(clave)) or 0) > 0 for clave in CAMPOS_DINERO_PS):
        return None
    return "superficie_navidad"


def documentos(datos: dict) -> tuple[Documento, ...]:
    if positivo(datos, "superficie_navidad"):
        return (Documento("constancia_plantacion", "Constancia de registro de plantación navideña",
                          "Mantenimiento navideño"),)
    return ()


TECNICOS = (
    ('superficie_total', 'Superficie total a incorporar (ha)'),
    ('comercial', 'Plantación forestal comercial (ha)'),
    ('maderable', 'Maderable (ha)'),
    ('navideno', 'Navideño (ha)'),
    ('agave', 'Agave (ha)'),
    ('celulosico', 'Celulósico (ha)'),
    ('dendroenergeticos', 'Dendroenergéticos (ha)'),
    ('follaje', 'Follaje (ha)'),
    ('biocombustible', 'Biocombustible (ha)'),
    ('agroforestal', 'Agroforestal (ha)'),
    ('otros', 'Otros (ha)'),
    ('mantenimiento_2023', 'Mantenimiento 2023 (ha)'),
    ('mantenimiento_2024', 'Mantenimiento 2024 (ha)'),
    ('mantenimiento_2025', 'Mantenimiento 2025 (ha)'),
    ('anio_establecimiento', 'Año de establecimiento'),
    ('superficie_navidad', 'Superficie navideña solicitada (ha)'),
    ('otro_programa', 'Beneficio de otro programa'),
    ('otro_programa_donde', 'Otro programa: dónde'),
)

POSTULACION = Postulacion(
    marcas=('otro_programa',),
    dependencias=(('otro_programa_donde', 'otro_programa'),),
    tecnicos=TECNICOS,
    nombre="Plantaciones Sustentables",
    campo=None,
    campo_por_modalidad=campo_declarado,
    adicionales=documentos,
    celdas_501=((4, 1, ("superficie_total",)), (5, 0, tuple(clave for clave, _ in TECNICOS[1:-2]))),
)
