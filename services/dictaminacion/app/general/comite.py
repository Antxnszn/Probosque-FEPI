"""Configuración de sesión, presencia y mayoría en los acuerdos del Comité."""

from dataclasses import dataclass
from datetime import date

Asientos = tuple[tuple[str, str], ...]
VOZ_COMUN = (
    ('contraloria', 'Contraloría'),
    ('finanzas', 'Finanzas'),
    ('juridica', 'Unidad Jurídica'),
    ('coordinacion', 'Coordinación de delegaciones'),
    ('area', 'Área del programa'),
)
VOTOS_RESTAURACION_PLANTACIONES = (
    ('presidencia', 'Presidencia'),
    ('secretaria', 'Secretaría técnica'),
    ('conafor', 'CONAFOR'),
    ('semarnat', 'SEMARNAT'),
    ('chapingo', 'Universidad Autónoma Chapingo'),
    ('uaemex', 'Universidad Autónoma del Estado de México'),
    ('ejidos', 'Ejidos, comunes y productores forestales'),
)
VOTOS_ACUSE = {"aprueba": "Aprueba", "no_aprueba": "No aprueba", "abstencion": "Abstención"}


@dataclass(frozen=True)
class Comite:
    votos: Asientos
    voz: Asientos
    reglamento: bool = False
    audiencia: bool = False
    nota_reasignacion: str = ""


@dataclass(frozen=True)
class Asiento:
    id: str
    presencia: str
    voto: str


@dataclass(frozen=True)
class Sesion:
    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    asientos: list[Asiento]


def _marcas_acuse(cuerpo: Sesion) -> dict[str, tuple[str, str]]:
    marcas: dict[str, tuple[str, str]] = {}
    for item in cuerpo.asientos:
        presencia = item.presencia if item.presencia in {"estuvo", "no_estuvo"} else ""
        voto = item.voto if item.voto in VOTOS_ACUSE else ""
        marcas[item.id] = (presencia, voto if presencia == "estuvo" else "")
    return marcas


def asistencia(cuerpo: Sesion, comite: Comite) -> dict:
    if not cuerpo.sesion.strip() or not cuerpo.acuerdo.strip() or not cuerpo.fecha.strip():
        raise ValueError("Faltan la sesión, el acuerdo o la fecha")
    if len(cuerpo.sesion.strip()) > 120 or len(cuerpo.acuerdo.strip()) > 120:
        raise ValueError("La sesión o el acuerdo pasa de 120 caracteres")
    try:
        dia = date.fromisoformat(cuerpo.fecha.strip())
    except ValueError as exc:
        raise ValueError("La fecha del acta no es válida") from exc
    marcas = _marcas_acuse(cuerpo)
    resultado = {
        "fecha": dia.strftime("%d/%m/%Y"), "reglamento": comite.reglamento,
        "minimo": 0, "presentes": 0, "aprueban": 0, "en_contra": 0, "abstenciones": 0,
        "votos": [], "voz": [],
    }
    if comite.reglamento:
        if marcas.get("reglamento", ("", ""))[0] != "estuvo":
            raise ValueError("El acuse exige el quórum del reglamento interno")
        return resultado
    votos = comite.votos
    minimo = len(votos) // 2 + 1
    presentes = sum(1 for clave, _ in votos if marcas.get(clave, ("", ""))[0] == "estuvo")
    aprueban = sum(1 for clave, _ in votos if marcas.get(clave) == ("estuvo", "aprueba"))
    en_contra = sum(1 for clave, _ in votos if marcas.get(clave) == ("estuvo", "no_aprueba"))
    abstenciones = sum(1 for clave, _ in votos if marcas.get(clave) == ("estuvo", "abstencion"))
    obligados = all(marcas.get(clave, ("", ""))[0] == "estuvo" for clave in ("presidencia", "secretaria", "contraloria"))
    if presentes < minimo or not obligados or aprueban < minimo:
        raise ValueError("La sesión no tiene las aprobaciones para el acuse")
    resultado.update(minimo=minimo, presentes=presentes, aprueban=aprueban, en_contra=en_contra, abstenciones=abstenciones)
    for clave, titulo in votos:
        presencia, voto = marcas.get(clave, ("", ""))
        resultado["votos"].append({"titulo": titulo, "presencia": presencia, "voto": VOTOS_ACUSE.get(voto, "Sin voto")})
    for clave, titulo in comite.voz:
        presencia = marcas.get(clave, ("", ""))[0]
        resultado["voz"].append({"titulo": titulo, "presencia": presencia})
    return resultado
