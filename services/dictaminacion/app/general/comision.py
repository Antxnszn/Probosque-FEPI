"""Comisión de Verificación Técnica del FIPASAHEM: contexto, validación y huella.

Las reglas se derivan del Reglamento Interno del Comité Técnico del FIPASAHEM,
artículos 31 a 34 (última reforma publicada el 14 de octubre de 2022):

- artículo 31: la Comisión se conforma para la calificación y determinación de
  las solicitudes beneficiadas;
- artículo 32: vigila y supervisa en el lugar las condiciones de los predios;
- artículo 33: la integran dos representantes de PROBOSQUE, uno de la CONAFOR y
  uno de la Comisión del Agua del Estado de México;
- artículo 34: realiza las visitas de campo acompañada por el dueño, poseedor,
  usufructuario, representante legal o comisariado; verifica el Anexo Técnico;
  recorre el predio; informa irregularidades al Comité Técnico y avala el
  puntaje obtenido. La recepción, verificación de gabinete y base geoestadística
  son responsabilidad exclusiva de PROBOSQUE.

El Reglamento no fija quórum ni votación de la Comisión: no se inventan.
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import date

ASIENTOS: tuple[tuple[str, str], ...] = (
    ("probosque_1", "PROBOSQUE"),
    ("probosque_2", "PROBOSQUE"),
    ("conafor", "CONAFOR"),
    ("caem", "CAEM"),
)
FUNDAMENTO = "Reglamento Interno del Comité Técnico del FIPASAHEM, artículos 31 a 34"
NOTA = "El Reglamento no fija quórum ni votación para la Comisión."


@dataclass(frozen=True)
class Politica:
    asientos: tuple[tuple[str, str], ...]
    fundamento: str = FUNDAMENTO
    nota: str = NOTA

    @property
    def claves(self) -> set[str]:
        return {clave for clave, _ in self.asientos}


@dataclass(frozen=True)
class Contexto:
    solicitud_id: int
    programa: str
    visita: str
    acuerdo: str
    fecha: date
    puntaje: int
    aval: bool
    integrantes: tuple[dict, ...]
    anexo: dict[str, str]
    observaciones: str
    irregularidades: tuple[dict, ...]
    referencia_documental: str
    emisor: str
    estado: str
    juridico: str
    tecnico: str
    puntaje_tecnico: int | None
    version: int


@dataclass(frozen=True)
class Final:
    solicitud_id: int
    programa: str
    visita: str
    acuerdo: str
    fecha: date
    puntaje: int
    aval: bool
    integrantes: list[dict]
    anexo: dict[str, str]
    observaciones: str
    irregularidades: list[dict]
    referencia_documental: str
    emisor: str
    estado_previo: str
    dictamen_juridico: str
    dictamen_tecnico: str
    puntaje_tecnico: int | None


def _texto(valor, limite: int) -> str:
    texto = " ".join(str(valor or "").split())
    if len(texto) > limite:
        raise ValueError("El texto pasa del límite")
    return texto


def _entero(valor, *, defecto: int | None = None) -> int | None:
    if valor is None or str(valor).strip() == "":
        return defecto
    if isinstance(valor, bool):
        raise ValueError("El número no es válido")
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError("El número no es válido") from exc


def _integrantes(datos) -> tuple[dict, ...]:
    if not isinstance(datos, list) or not datos:
        raise ValueError("La verificación registra a los integrantes que asistieron")
    vistos_asiento: set[str] = set()
    vistos_nombre: set[str] = set()
    resultado = []
    for item in datos:
        if not isinstance(item, dict):
            raise ValueError("El integrante no es válido")
        asiento = str(item.get("asiento") or "").strip()
        nombre = _texto(item.get("nombre"), 120)
        if not asiento or not nombre:
            raise ValueError("El integrante necesita asiento y nombre")
        if asiento in vistos_asiento:
            raise ValueError("El asiento está repetido")
        if nombre.lower() in vistos_nombre:
            raise ValueError("La persona ocupa más de un asiento")
        vistos_asiento.add(asiento)
        vistos_nombre.add(nombre.lower())
        resultado.append({"asiento": asiento, "nombre": nombre})
    return tuple(resultado)


def _anexo(datos) -> dict[str, str]:
    if datos is None:
        return {}
    if not isinstance(datos, dict):
        raise ValueError("El Anexo Técnico verificado no es válido")
    if len(datos) > 30:
        raise ValueError("El Anexo Técnico verificado tiene demasiados campos")
    resultado = {}
    for clave, valor in datos.items():
        nombre = _texto(clave, 60)
        if not nombre:
            raise ValueError("El campo del Anexo Técnico no tiene nombre")
        resultado[nombre] = _texto(valor, 500)
    return resultado


def _irregularidades(datos) -> tuple[dict, ...]:
    if not datos:
        return ()
    if not isinstance(datos, list):
        raise ValueError("Las irregularidades no son válidas")
    resultado = []
    for item in datos:
        if not isinstance(item, dict):
            raise ValueError("La irregularidad no es válida")
        descripcion = _texto(item.get("descripcion"), 1000)
        if not descripcion:
            raise ValueError("La irregularidad necesita descripción")
        resultado.append({"descripcion": descripcion, "fundamento": _texto(item.get("fundamento"), 500)})
    return tuple(resultado)


def contexto(datos: dict) -> Contexto:
    if not isinstance(datos, dict):
        raise ValueError("La verificación no es válida")
    solicitud_id = _entero(datos.get("solicitud_id"), defecto=0)
    if not solicitud_id or solicitud_id <= 0:
        raise ValueError("La verificación no indica la solicitud")
    try:
        fecha = date.fromisoformat(str(datos.get("fecha") or ""))
    except ValueError as exc:
        raise ValueError("La fecha de la verificación no es válida") from exc
    aval = datos.get("aval")
    if not isinstance(aval, bool):
        raise ValueError("La verificación indica si avala o no el puntaje")
    return Contexto(
        solicitud_id=solicitud_id,
        programa=str(datos.get("programa") or "").strip().upper(),
        visita=_texto(datos.get("visita"), 120),
        acuerdo=_texto(datos.get("acuerdo"), 120),
        fecha=fecha,
        puntaje=_entero(datos.get("puntaje"), defecto=0),
        aval=aval,
        integrantes=_integrantes(datos.get("integrantes")),
        anexo=_anexo(datos.get("anexo")),
        observaciones=_texto(datos.get("observaciones"), 4000),
        irregularidades=_irregularidades(datos.get("irregularidades")),
        referencia_documental=_texto(datos.get("referencia_documental"), 240),
        emisor=_texto(datos.get("emisor"), 200),
        estado=str(datos.get("estado") or "").strip(),
        juridico=str(datos.get("juridico") or "").strip(),
        tecnico=str(datos.get("tecnico") or "").strip(),
        puntaje_tecnico=_entero(datos.get("puntaje_tecnico")),
        version=_entero(datos.get("version"), defecto=0),
    )


def validar(fila: Contexto, politica: Politica) -> Final:
    if not fila.programa:
        raise ValueError("Falta el programa de la solicitud")
    if fila.juridico != "procedente" or fila.tecnico != "factible":
        raise ValueError("La solicitud no ha sido validada por las áreas receptora y jurídica")
    if not fila.visita or not fila.acuerdo:
        raise ValueError("La visita y el acuerdo son obligatorios")
    if not 0 <= fila.puntaje <= 100:
        raise ValueError("El puntaje avalado va de 0 a 100")
    for item in fila.integrantes:
        if item["asiento"] not in politica.claves:
            raise ValueError("El asiento no pertenece a la Comisión de Verificación Técnica")
    if fila.aval:
        if fila.puntaje_tecnico is not None and fila.puntaje != fila.puntaje_tecnico:
            raise ValueError("El aval corresponde al puntaje del dictamen técnico")
    elif not fila.observaciones:
        raise ValueError("No avalar el puntaje exige observaciones")
    return Final(
        solicitud_id=fila.solicitud_id,
        programa=fila.programa,
        visita=fila.visita,
        acuerdo=fila.acuerdo,
        fecha=fila.fecha,
        puntaje=fila.puntaje,
        aval=fila.aval,
        integrantes=list(fila.integrantes),
        anexo=dict(fila.anexo),
        observaciones=fila.observaciones,
        irregularidades=list(fila.irregularidades),
        referencia_documental=fila.referencia_documental,
        emisor=fila.emisor,
        estado_previo=fila.estado,
        dictamen_juridico=fila.juridico,
        dictamen_tecnico=fila.tecnico,
        puntaje_tecnico=fila.puntaje_tecnico,
    )


def huella(fila: Final, actor_id: int) -> str:
    datos = {
        "acto": "verificacion-comision-psahem",
        "solicitud_id": fila.solicitud_id,
        "visita": fila.visita,
        "acuerdo": fila.acuerdo,
        "fecha": fila.fecha.isoformat(),
        "puntaje": fila.puntaje,
        "aval": fila.aval,
        "integrantes": sorted(fila.integrantes, key=lambda item: item["asiento"]),
        "observaciones": fila.observaciones,
        "irregularidades": fila.irregularidades,
        "actor_id": actor_id,
    }
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def huella_reversion(solicitud_id: int, motivo: str, actor_id: int, version: int) -> str:
    datos = {"acto": "reversion-comision-psahem", "solicitud_id": solicitud_id, "motivo": motivo,
             "actor_id": actor_id, "version": version}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
