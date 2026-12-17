"""Casos de uso de convocatorias.

Coordinan las reglas generales, el repositorio y el almacenamiento de archivos.
No dependen de FastAPI ni deciden estados HTTP.
"""

import base64
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.general.acceso import visible
from app.general.errores import Conflicto, NoEncontrado
from app.general.estado import exigir_borrador, exigir_eliminable, exigir_publicada
from app.general.listas import historico
from app.general.publicacion import (
    validar_anexo,
    validar_fechas,
    validar_programa_individual,
    validar_programas,
    validar_publicacion,
    validar_tipo,
)
from app.infraestructura import archivos, repositorio
from app.infraestructura.modelos import Anexo, Convocatoria
from app.programas import ConvocatoriaInvalida, programa_de


@dataclass(frozen=True)
class Archivo:
    nombre: str
    contenido: bytes


def _marcar(fila: Convocatoria, quien: dict, alta: bool = False) -> None:
    if alta:
        fila.creado_por = quien["id"] or None
    fila.modificado_por = quien["id"] or None
    fila.modificado_en = datetime.utcnow()


def _exigir_libre(db: Session, claves: list[str], excepto: int | None = None) -> None:
    """Un programa admite una convocatoria abierta. La histórica no lo ocupa."""
    ocupado = repositorio.programa_ocupado(db, claves, excepto)
    if ocupado:
        raise ConvocatoriaInvalida(f"Ya existe una convocatoria de {programa_de(ocupado).nombre}")


def _visible(fila: Convocatoria | None, quien: dict) -> Convocatoria:
    if fila is None or not visible(fila, quien):
        raise NoEncontrado("La convocatoria no existe")
    return fila


def listar(db: Session, quien: dict) -> list[Convocatoria]:
    return [fila for fila in repositorio.listar(db) if visible(fila, quien)]


def detalle(db: Session, convocatoria_id: int, quien: dict) -> Convocatoria:
    return _visible(repositorio.carga(db, convocatoria_id), quien)


def crear(db: Session, cuerpo, quien: dict) -> Convocatoria:
    titulo = cuerpo.titulo.strip()
    if not titulo:
        raise ConvocatoriaInvalida("La convocatoria necesita un título")
    validar_fechas(cuerpo.vigencia_inicio, cuerpo.vigencia_fin)
    validar_tipo("individual", cuerpo.programas, publicar=False)
    claves = validar_programa_individual(cuerpo.programas)
    _exigir_libre(db, claves)
    fila = Convocatoria(
        titulo=titulo,
        texto=cuerpo.texto.strip(),
        tipo="individual",
        vigencia_inicio=cuerpo.vigencia_inicio,
        vigencia_fin=cuerpo.vigencia_fin,
    )
    db.add(fila)
    db.flush()
    repositorio.reemplazar_programas(db, fila, claves)
    repositorio.reemplazar_documentos(db, fila, cuerpo.documentos)
    _marcar(fila, quien, alta=True)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def cambiar(db: Session, convocatoria_id: int, cuerpo, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_borrador(fila.estado)
    if cuerpo.titulo is not None:
        titulo = cuerpo.titulo.strip()
        if not titulo:
            raise ConvocatoriaInvalida("La convocatoria necesita un título")
        fila.titulo = titulo
    if cuerpo.texto is not None:
        fila.texto = cuerpo.texto.strip()
    inicio = cuerpo.vigencia_inicio or fila.vigencia_inicio
    fin = cuerpo.vigencia_fin or fila.vigencia_fin
    validar_fechas(inicio, fin)
    fila.vigencia_inicio = inicio
    fila.vigencia_fin = fin
    fila.tipo = "individual"
    if cuerpo.programas is not None:
        claves = validar_programa_individual(cuerpo.programas)
        _exigir_libre(db, claves, excepto=fila.id)
        repositorio.reemplazar_programas(db, fila, claves)
    validar_tipo(fila.tipo, [item.programa for item in fila.programas], publicar=False)
    validar_programa_individual([item.programa for item in fila.programas])
    if cuerpo.documentos is not None:
        repositorio.reemplazar_documentos(db, fila, cuerpo.documentos)
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def publicar(db: Session, convocatoria_id: int, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_borrador(fila.estado)
    validar_publicacion(
        fila.titulo,
        fila.vigencia_inicio,
        fila.vigencia_fin,
        [item.programa for item in fila.programas],
        bool(fila.ruta_pdf),
        fila.texto,
    )
    fila.tipo = "individual"
    fila.estado = "publicada"
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def cerrar(db: Session, convocatoria_id: int, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    if fila.estado == "historica":
        raise Conflicto("El ejercicio de esta convocatoria ya está cerrado")
    exigir_publicada(fila.estado)
    fila.estado = "historica"
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def eliminar(db: Session, convocatoria_id: int, quien: dict) -> int:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_eliminable(fila.estado)
    archivos.borrar_carpeta(fila.id)
    db.delete(fila)
    repositorio.confirmar(db)
    return convocatoria_id


def _guardar_pdf(solicitud_id: int, archivo: Archivo) -> str:
    if Path(archivo.nombre or "").suffix.lower() != ".pdf" or not archivo.contenido.startswith(b"%PDF-"):
        raise ConvocatoriaInvalida("La convocatoria necesita un PDF válido")
    return archivos.guardar(solicitud_id, archivo.nombre, archivo.contenido, "convocatoria")


def subir_pdf(db: Session, convocatoria_id: int, archivo: Archivo, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_borrador(fila.estado)
    fila.ruta_pdf = _guardar_pdf(fila.id, archivo)
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def subir_reglas(db: Session, convocatoria_id: int, archivo: Archivo, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_borrador(fila.estado)
    fila.ruta_reglas = archivos.guardar(fila.id, archivo.nombre, archivo.contenido, "reglas")
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def bajar_reglas(db: Session, convocatoria_id: int, quien: dict) -> tuple[Path, str]:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    if not fila.ruta_reglas:
        raise NoEncontrado("Esta convocatoria no tiene el documento de reglas de negocio")
    return archivos.ruta_absoluta(fila.id, fila.ruta_reglas), f"reglas-de-negocio{Path(fila.ruta_reglas).suffix}"


def bajar_pdf(db: Session, convocatoria_id: int, quien: dict) -> tuple[Path, str]:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    if not fila.ruta_pdf:
        raise NoEncontrado("Esta convocatoria no tiene PDF")
    return archivos.ruta_absoluta(fila.id, fila.ruta_pdf), "convocatoria.pdf"


def publicar_resultado(db: Session, convocatoria_id: int, archivo: Archivo, quien: dict) -> Convocatoria:
    fila = repositorio.carga(db, convocatoria_id)
    if fila is None:
        raise NoEncontrado("La convocatoria no existe")
    exigir_publicada(fila.estado)
    if not (archivo.nombre or "").lower().endswith(".pdf"):
        raise ConvocatoriaInvalida("La lista tiene que ser un PDF")
    previos = []
    for anexo in list(fila.anexos):
        if anexo.tipo != "resultado" or anexo.origen != "comite" or anexo.programa:
            continue
        try:
            previos.append(archivos.ruta_absoluta(fila.id, anexo.ruta))
        except NoEncontrado:
            pass
        db.delete(anexo)
    db.flush()
    db.add(
        Anexo(
            convocatoria_id=fila.id,
            nombre="Resultados del comité",
            tipo="resultado",
            origen="comite",
            ruta=archivos.guardar(fila.id, archivo.nombre, archivo.contenido, "resultado"),
        )
    )
    _marcar(fila, quien)
    repositorio.confirmar(db)
    for ruta in previos:
        ruta.unlink(missing_ok=True)
    return repositorio.carga(db, fila.id)


def _huella(contenido: bytes, programa: str, cuerpo) -> str:
    """Identifica una publicación por su contenido y sus datos de acta."""
    partes = [programa, cuerpo.tipo or "primera", cuerpo.sesion, cuerpo.acuerdo, cuerpo.fecha]
    return hashlib.sha256(contenido).hexdigest() + "|" + "|".join(partes)


def _vigente(guardadas: dict, programa: str) -> dict:
    anterior = guardadas.get(programa)
    if not isinstance(anterior, dict):
        return {}
    return anterior.get("vigente") if isinstance(anterior.get("vigente"), dict) else anterior


def guardar_listas_publicadas(
    db: Session, convocatoria_id: int, cuerpo, quien: dict, operacion_id: str = "",
) -> Convocatoria:
    fila = repositorio.carga(db, convocatoria_id)
    if fila is None:
        raise NoEncontrado("La convocatoria no existe")
    exigir_publicada(fila.estado)
    programa = cuerpo.programa.strip().upper()
    if programa not in {item.programa for item in fila.programas}:
        raise ConvocatoriaInvalida("Ese programa no está en la convocatoria")
    try:
        contenido = base64.b64decode(cuerpo.pdf_base64)
    except Exception as exc:
        raise ConvocatoriaInvalida("La lista no trae un PDF") from exc
    if not contenido.startswith(b"%PDF-"):
        raise ConvocatoriaInvalida("La lista tiene que ser un PDF")
    operacion_id = (operacion_id or "").strip()
    if operacion_id and not re.fullmatch(r"[A-Za-z0-9._-]{8,64}", operacion_id):
        raise ConvocatoriaInvalida("El identificador de operación no es válido")
    guardadas = archivos.leer_listas(fila.id)
    if operacion_id and _vigente(guardadas, programa).get("operacion_id") == operacion_id:
        # La operación ya se aplicó; un reintento no agrega anexos ni historial.
        return fila
    huella = _huella(contenido, programa, cuerpo)
    if _vigente(guardadas, programa).get("huella") == huella:
        # La misma publicación repetida no agrega anexos ni historial.
        return fila
    ficha = programa_de(programa)
    nombre = cuerpo.nombre_programa.strip() or ficha.nombre
    anexo = Anexo(
        convocatoria_id=fila.id,
        nombre=f"Listas de {nombre}",
        tipo="resultado",
        origen="comite",
        programa=programa,
        ruta=archivos.guardar_bytes(fila.id, contenido, "listas", ".pdf"),
    )
    db.add(anexo)
    db.flush()
    anterior = guardadas.get(programa) if isinstance(guardadas.get(programa), dict) else {}
    guardadas[programa] = {
        "programa": programa,
        "nombre_programa": nombre,
        "vigente": {
            "tipo": cuerpo.tipo or "primera",
            "sesion": cuerpo.sesion,
            "acuerdo": cuerpo.acuerdo,
            "fecha": cuerpo.fecha,
            "pdf_id": anexo.id,
            "beneficiarios": cuerpo.beneficiarios,
            "espera": cuerpo.espera,
            "no_factibles": cuerpo.no_factibles,
            "huella": huella,
            "operacion_id": operacion_id,
        },
        "anteriores": historico(anterior),
    }
    archivos.guardar_listas(fila.id, guardadas)
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def subir_anexo(db: Session, convocatoria_id: int, nombre: str, tipo: str, programa: str, archivo: Archivo, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_borrador(fila.estado)
    limpio, clave = validar_anexo(nombre, tipo, programa, {item.programa for item in fila.programas})
    anexo = Anexo(
        convocatoria_id=fila.id,
        nombre=limpio,
        tipo=tipo,
        programa=clave,
        ruta=archivos.guardar(fila.id, archivo.nombre, archivo.contenido, "anexo"),
    )
    db.add(anexo)
    _marcar(fila, quien)
    repositorio.confirmar(db)
    return repositorio.carga(db, fila.id)


def quitar_anexo(db: Session, convocatoria_id: int, anexo_id: int, quien: dict) -> Convocatoria:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    exigir_borrador(fila.estado)
    anexo = next((item for item in fila.anexos if item.id == anexo_id), None)
    if anexo is None:
        raise NoEncontrado("El anexo no existe")
    try:
        ruta = archivos.ruta_absoluta(fila.id, anexo.ruta)
    except NoEncontrado:
        ruta = None
    db.delete(anexo)
    _marcar(fila, quien)
    repositorio.confirmar(db)
    if ruta is not None:
        ruta.unlink(missing_ok=True)
    return repositorio.carga(db, fila.id)


def bajar_anexo(db: Session, convocatoria_id: int, anexo_id: int, quien: dict) -> tuple[Path, str]:
    fila = _visible(repositorio.carga(db, convocatoria_id), quien)
    anexo = next((item for item in fila.anexos if item.id == anexo_id), None)
    if anexo is None:
        raise NoEncontrado("El anexo no existe")
    return archivos.ruta_absoluta(fila.id, anexo.ruta), f"anexo{Path(anexo.ruta).suffix}"
