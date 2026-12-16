"""Invariantes del acto jurídico y de su revisión documental.

El acto pertenece a Dictaminación. Expediente Digital conserva los documentos y
la proyección de lectura del expediente; no decide la marca ni el estado.
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from app.general.dictamen import Conflicto

MARCAS = {"procedente", "no_procedente"}
ESTADO_EMITIDO = "dictaminada_juridico"
ESTADO_PREVIO = "recibida"


@dataclass(frozen=True)
class DocumentoLegal:
    archivo_id: int
    titulo: str = ""
    version: int = 0


@dataclass(frozen=True)
class MarcaDocumento:
    archivo_id: int
    correcto: bool
    nota: str = ""
    nota_subsanacion: str = ""
    version: int = 0


@dataclass(frozen=True)
class Contexto:
    solicitud_id: int
    programa: str
    estado: str
    version: int
    dictamen: str
    revision: tuple[dict, ...]
    documentos: tuple[DocumentoLegal, ...]
    folio: str = ""
    nombre_solicitante: str = ""
    documento_id: int | None = None
    documento_ruta: str = ""


@dataclass(frozen=True)
class RevisionFinal:
    marca: str
    estado: str
    criterio: str
    error_documento: str
    revision: list[dict]


def _entero(valor, nombre: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ValueError(f"{nombre} debe ser un entero no negativo")
    return valor


def contexto(datos: dict) -> Contexto:
    """Normaliza la fotografía del expediente recibida del custodio documental."""
    if not isinstance(datos, dict):
        raise ValueError("El contexto del expediente no es válido")
    documentos = tuple(
        DocumentoLegal(
            archivo_id=_entero(item.get("archivo_id"), "archivo_id"),
            titulo=str(item.get("titulo") or ""),
            version=_entero(item.get("version", 0), "version"),
        )
        for item in datos.get("documentos") or []
    )
    revision = tuple(item for item in datos.get("revision") or [] if isinstance(item, dict))
    return Contexto(
        solicitud_id=_entero(datos.get("solicitud_id"), "solicitud_id"),
        programa=str(datos.get("programa") or "").strip().upper(),
        estado=str(datos.get("estado") or "").strip(),
        version=_entero(datos.get("version", 0), "version"),
        dictamen=str(datos.get("dictamen") or "").strip(),
        revision=revision,
        documentos=documentos,
        folio=str(datos.get("folio") or ""),
        nombre_solicitante=str(datos.get("nombre_solicitante") or ""),
        documento_id=datos.get("documento_id"),
        documento_ruta=str(datos.get("documento_ruta") or ""),
    )


def marcas(entradas: list[dict]) -> tuple[MarcaDocumento, ...]:
    resultado = []
    for item in entradas:
        if not isinstance(item, dict):
            raise ValueError("La revisión de documentos no se pudo leer")
        try:
            resultado.append(
                MarcaDocumento(
                    archivo_id=_entero(item.get("archivo_id"), "archivo_id"),
                    correcto=bool(item.get("correcto")),
                    nota=str(item.get("nota") or "").strip(),
                    nota_subsanacion=str(item.get("nota_subsanacion") or "").strip(),
                    version=_entero(item.get("version", 0), "version"),
                )
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("La revisión de documentos no se pudo leer") from exc
    return tuple(resultado)


def _versiones(revision: tuple[dict, ...]) -> dict[int, int]:
    return {
        int(item["archivo_id"]): int((item.get("borrador") or {}).get("version", 0))
        for item in revision
        if isinstance(item, dict) and item.get("archivo_id") is not None
    }


def _finalizar(actual: tuple[dict, ...], marcas_finales: list[dict], actor_id: int, ahora: str) -> list[dict]:
    anteriores = {item["archivo_id"]: item for item in actual if isinstance(item, dict) and "archivo_id" in item}
    resultado = []
    for marca in marcas_finales:
        previo = anteriores.pop(marca["archivo_id"], {})
        historial = list(previo.get("historial") or [])
        if "correcto" in previo:
            historial.append({k: v for k, v in previo.items() if k not in {"historial", "borrador"}})
        if previo.get("borrador"):
            historial.append(previo["borrador"])
        marca.update(
            {
                "area": "unidad_juridica",
                "usuario_id": actor_id,
                "fecha": ahora,
                "visibilidad": "interna",
                "historial": historial,
            }
        )
        resultado.append(marca)
    resultado.extend(anteriores.values())
    return resultado


def validar_emision(
    fila: Contexto,
    procede: str,
    entradas: tuple[MarcaDocumento, ...],
    actor_id: int,
    *,
    criterio: str,
    error_documento: str,
    ahora: datetime | None = None,
) -> RevisionFinal:
    """Aplica las invariantes del dictamen jurídico antes de persistirlo."""
    if fila.estado != ESTADO_PREVIO:
        raise Conflicto("Solo se dictamina una solicitud ya recibida")
    marca = (procede or "").strip().lower()
    if marca not in MARCAS:
        raise ValueError("La marca es procedente o no procedente")
    ids = {documento.archivo_id for documento in fila.documentos}
    entradas = tuple(entrada for entrada in entradas if entrada.archivo_id > 0)
    vistos: set[int] = set()
    for entrada in entradas:
        if entrada.archivo_id in vistos:
            raise ValueError("Documento duplicado o no revisable")
        vistos.add(entrada.archivo_id)
    if vistos != ids:
        raise ValueError("Falta marcar la documentación legal")
    versiones = _versiones(fila.revision)
    for entrada in entradas:
        if entrada.version != versiones.get(entrada.archivo_id, 0):
            raise Conflicto("La revisión cambió; recarga antes de finalizar")
        if not entrada.correcto and not entrada.nota:
            raise ValueError("Escribe las observaciones del documento")
        if error_documento and not entrada.correcto:
            raise ValueError(error_documento)
    titulos = {documento.archivo_id: documento.titulo for documento in fila.documentos}
    guardadas = [
        {
            "archivo_id": entrada.archivo_id,
            "correcto": entrada.correcto,
            "nota": entrada.nota,
            "nota_subsanacion": entrada.nota_subsanacion,
            "titulo": titulos.get(entrada.archivo_id, ""),
        }
        for entrada in entradas
    ]
    momento = (ahora or datetime.now(timezone.utc)).isoformat()
    revision = _finalizar(fila.revision, guardadas, actor_id, momento)
    return RevisionFinal(
        marca=marca,
        estado=ESTADO_EMITIDO,
        criterio=criterio,
        error_documento=error_documento,
        revision=revision,
    )


def validar_version(actual: int, esperada: int) -> None:
    if actual != esperada:
        raise Conflicto("La versión del dictamen cambió; recarga antes de continuar")


def huella_emision(fila: Contexto, procede: str, entradas: tuple[MarcaDocumento, ...], emisor: str, actor_id: int) -> str:
    datos = {
        "acto": "dictamen-juridico",
        "solicitud_id": fila.solicitud_id,
        "programa": fila.programa,
        "estado": fila.estado,
        "version": fila.version,
        "procede": (procede or "").strip().lower(),
        "emisor": (emisor or "").strip(),
        "actor_id": actor_id,
        "documentos": sorted(
            [
                {
                    "archivo_id": entrada.archivo_id,
                    "correcto": entrada.correcto,
                    "nota": entrada.nota,
                    "nota_subsanacion": entrada.nota_subsanacion,
                    "version": entrada.version,
                }
                for entrada in entradas
                if entrada.archivo_id > 0
            ],
            key=lambda item: item["archivo_id"],
        ),
    }
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def huella_reversion(solicitud_id: int, motivo: str, actor_id: int) -> str:
    datos = {"acto": "reversion-dictamen-juridico", "solicitud_id": solicitud_id,
             "motivo": (motivo or "").strip(), "actor_id": actor_id}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def huella_registro(registro: dict) -> str:
    return hashlib.sha256(
        json.dumps(registro, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()
