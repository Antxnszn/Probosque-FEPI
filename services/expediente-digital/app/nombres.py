"""Nombre uniforme de cada documento: programa_documento_prefolio_año, o el folio si ya existe."""

import re
import unicodedata

from app.modelos import DocumentoSolicitud, PersonaSolicitud, Solicitud

TITULOS = {
    "identificacion": "Identificación oficial",
    "curp": "CURP",
    "comprobante": "Comprobante de domicilio",
    "acta_constitutiva": "Acta constitutiva",
    "acta_eleccion": "Acta de elección",
    "acta_predio": "Acta de asamblea del predio",
    "carta_poder": "Carta poder",
    "tenencia": "Acreditación de propiedad o posesión",
    "fo_pb_502": "FO-PB-502",
    "registro_plantacion": "Registro de la plantación",
    "proyecto_tecnico": "Proyecto técnico de restauración",
    "constancia_plantacion": "Constancia de registro de plantación",
    "oficio_autorizacion": "Oficio de autorización",
    "autorizacion_centro": "Autorización de funcionamiento",
    "carta_abastecimiento": "Carta de abastecimiento",
    "croquis_industria": "Croquis de la industria",
    "certificado_fsc": "Certificado FSC",
    "acuse": "Acuse de envío",
    "acuse_recepcion": "Acuse de recepción",
    "fo_pb_505": "FO-PB-505",
    "dictamen_tecnico": "Dictamen técnico",
}


def titulo_de(documento: DocumentoSolicitud, personas: dict[int, PersonaSolicitud]) -> str:
    if documento.titulo:
        return documento.titulo
    if documento.clase == "pedido":
        base = (documento.nombre or "Documento").rsplit(".", 1)[0]
    else:
        base = TITULOS.get(documento.clase, documento.clase.replace("_", " "))
    persona = personas.get(documento.persona_id or 0)
    if persona is None:
        return base
    quien = " ".join(parte for parte in (persona.nombre, persona.primer_apellido) if parte and parte.strip())
    return f"{base} · {quien}" if quien else base


def uniformar_nombres(fila: Solicitud) -> bool:
    if not (fila.prefolio or fila.folio):
        return False
    personas = {persona.id: persona for persona in fila.personas}
    cambio = False
    conteo: dict[str, int] = {}
    for documento in sorted(fila.documentos, key=lambda item: item.id):
        if not documento.titulo:
            documento.titulo = titulo_de(documento, personas)
            cambio = True
        nombre = _nombre(fila, documento, personas)
        conteo[nombre] = conteo.get(nombre, 0) + 1
        if conteo[nombre] > 1:
            raiz, extension = nombre.rsplit(".", 1)
            nombre = f"{raiz}-{conteo[nombre]}.{extension}"
        if documento.nombre != nombre:
            documento.nombre = nombre
            cambio = True
    return cambio


def _nombre(fila: Solicitud, documento: DocumentoSolicitud, personas: dict[int, PersonaSolicitud]) -> str:
    programa = (fila.programa or "PROG").upper()
    pieza = _slug(documento.clase.replace("_", "-"))
    if documento.clase == "pedido":
        pieza = _slug(titulo_de(documento, personas).split("·")[0]) or "documento"
    persona = personas.get(documento.persona_id or 0)
    if persona and persona.papel and persona.papel not in pieza:
        pieza = f"{pieza}-{_slug(persona.papel)}"
    referencia = (fila.folio or fila.prefolio or f"SOL-{fila.id}").replace(" ", "")
    return f"{programa}_{pieza}_{referencia}_{_anio(fila)}.pdf"


def _anio(fila: Solicitud) -> str:
    encontrado = re.search(r"(20\d{2})", f"{fila.prefolio} {fila.folio}")
    return encontrado.group(1) if encontrado else "2026"


def _slug(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto or "")
    base = "".join(letra for letra in base if unicodedata.category(letra) != "Mn")
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()
    return base[:60]
