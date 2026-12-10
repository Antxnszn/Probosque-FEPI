"""Llena los formatos oficiales FO-PB-501 y FO-PB-502 y los pasa a PDF."""

import os
import re
import shutil
import subprocess
import zipfile
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from app.modelos import PersonaSolicitud, Solicitud

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WPS = "{http://schemas.microsoft.com/office/word/2010/wordprocessingShape}"
XML = "{http://www.w3.org/XML/1998/namespace}"
PLANTILLAS = Path(__file__).resolve().parent / "plantillas"
FUENTE = "Montserrat"
TAMANO = "16"
CAJAS_GRUPO = (
    (2, 0, 1, 0, "mujeres_pueblos_indigenas"),
    (2, 0, 1, 1, "afromexicanas"),
    (2, 0, 1, 3, "enfermedades_cronicas"),
    (3, 0, 1, 0, "victimas"),
    (3, 1, 1, 0, "repatriadas"),
    (3, 2, 1, 0, "cuidadoras"),
    (3, 3, 1, 0, "ninguno"),
)
IDENTIFICACIONES = {"ine": "INE", "pasaporte": "Pasaporte", "otra": "Otra oficial con fotografía"}


def pdf_de_docx(contenido: bytes, destino: Path) -> bytes:
    carpeta = destino.parent / f"{destino.stem}-docx"
    if carpeta.exists():
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True)
    origen = carpeta / "formato.docx"
    origen.write_bytes(contenido)
    entorno = {**os.environ, "HOME": "/tmp"}
    subprocess.run(
        ["soffice", "--headless", "--norestore", "--convert-to", "pdf", "--outdir", str(carpeta), str(origen)],
        check=True,
        capture_output=True,
        timeout=180,
        env=entorno,
    )
    pdf = next(carpeta.glob("*.pdf")).read_bytes()
    shutil.rmtree(carpeta, ignore_errors=True)
    return pdf


def docx_501(fila: Solicitud, firma: str) -> bytes:
    ruta = PLANTILLAS / ("FO-PB-501B.docx" if fila.programa == "MFS" else "FO-PB-501A.docx")
    raiz = _abrir(ruta)
    if fila.programa == "MFS":
        _llenar_501_b(raiz, fila, firma)
    else:
        _llenar_501_a(raiz, fila, firma)
    return _guardar(ruta, raiz)


def docx_502(fila: Solicitud, firma: str) -> bytes:
    ruta = PLANTILLAS / "FO-PB-502.docx"
    personas = list(_personas(fila)) or [PersonaSolicitud(papel="titular", nombre="")]
    base = _abrir(ruta)
    _llenar_502(base, fila, personas[0], firma)
    for persona in personas[1:]:
        extra = _abrir(ruta)
        _llenar_502(extra, fila, persona, firma)
        _anexar(base, extra)
    return _guardar(ruta, base)


def _llenar_501_a(raiz: ET.Element, fila: Solicitud, firma: str) -> None:
    tablas = _tablas(raiz)
    _valor(_celda(tablas[0], 0, 2), fila.prefolio or fila.folio or "")
    refrendos = ", ".join(f"{item.anio}: {item.folio}" for item in fila.refrendos if (item.folio or "").strip())
    if refrendos:
        _valor(_celda(tablas[0], 0, 4), refrendos)
    tipo = tablas[1]
    marcas = {"propietario": (1, 1), "poseedor": (1, 2), "nucleo_agrario": (1, 3), "sociedad": (1, 4)}
    if fila.etiqueta in marcas:
        renglon, columna = marcas[fila.etiqueta]
        _marcar_parentesis(_celda(tipo, renglon, columna))
    elif fila.etiqueta == "otro":
        _marcar_texto(_celda(tipo, 2, 1), "Otro", "Otro: X")
    denominacion = next((persona.nombre for persona in fila.personas if persona.papel == "denominacion" and persona.nombre.strip()), "")
    if denominacion:
        _valor(_celda(tipo, 3, 1), denominacion)
    for indice, papel in enumerate(("titular", "secretaria", "tesoreria", "segunda")):
        persona = next((item for item in fila.personas if item.papel == papel and item.nombre.strip()), None)
        if persona is None:
            continue
        _valor(_celda(tipo, 5 + indice, 1), persona.nombre)
        _valor(_celda(tipo, 5 + indice, 2), persona.primer_apellido)
        _valor(_celda(tipo, 5 + indice, 3), persona.segundo_apellido)
    _marcar_grupos(tablas, fila.grupo or "")
    predio = tablas[4]
    _valor(_celda(predio, 2, 0), fila.nombre_predio or "")
    _valor(_celda(predio, 4, 0), fila.municipio or "")
    _valor(_celda(predio, 4, 1), fila.localidad or "")
    _marcar_sino(_celda(predio, 4, 2), fila.programa_manejo)
    _marcar_sino(_celda(predio, 4, 3), fila.tiene_certificado, fila.tipo_certificado or "")
    _llenar_programa(tablas[5], fila)
    recepción = tablas[8]
    _valor(_celda(recepción, 0, 1), fila.nombre_predio or "")
    _valor(_celda(recepción, 1, 1), fila.municipio or "")
    _valor(_celda(recepción, 2, 1), fila.prefolio or fila.folio or "")
    _llenar_recepcion(fila, _celda(tablas[0], 0, 0), _celda(recepción, 0, 2), _celda(recepción, 3, 0), _celda(tablas[11], 1, 2), _celda(tablas[11], 0, 4))
    _observaciones_en_lineas(raiz, fila.observaciones or "")
    presentes = {documento.clase for documento in fila.documentos} | {"fo_pb_502"}
    for clase, renglon in {
        "identificacion": 1, "curp": 2, "fo_pb_502": 3, "tenencia": 4,
        "acta_predio": 5, "acta_eleccion": 6, "acta_constitutiva": 7, "carta_poder": 8,
        "proyecto_tecnico": 9, "registro_plantacion": 10, "constancia_plantacion": 10,
    }.items():
        if clase in presentes:
            _valor(_celda(tablas[9], renglon, 1), "X")
    quien = next((persona for persona in _personas(fila) if persona.papel == "titular"), None)
    _antefirma(_celda(tablas[10], 0, 0), [_nombre(quien), firma])
    secretaria = next((persona for persona in _personas(fila) if persona.papel == "secretaria"), None)
    tesoreria = next((persona for persona in _personas(fila) if persona.papel == "tesoreria"), None)
    if secretaria is not None:
        _antefirma(_celda(tablas[10], 0, 2), [_nombre(secretaria)])
    if tesoreria is not None:
        _antefirma(_celda(tablas[10], 0, 4), [_nombre(tesoreria)])


def _llenar_501_b(raiz: ET.Element, fila: Solicitud, firma: str) -> None:
    tablas = _tablas(raiz)
    _valor(_celda(tablas[0], 0, 3), fila.prefolio or fila.folio or "")
    personas = tablas[1]
    for indice, papel in enumerate(("titular", "secretaria", "tesoreria", "segunda")):
        persona = next((item for item in fila.personas if item.papel == papel and item.nombre.strip()), None)
        if persona is None:
            continue
        _valor(_celda(personas, 4 + indice, 1), persona.nombre)
        _valor(_celda(personas, 4 + indice, 2), persona.primer_apellido)
        _valor(_celda(personas, 4 + indice, 3), persona.segundo_apellido)
    predio = tablas[2]
    _valor(_celda(predio, 2, 0), fila.nombre_predio or "")
    if len(_filas(predio)) > 4:
        _valor(_celda(predio, 4, 0), fila.municipio or "")
        if len(_filas(predio)[4].findall(f"{W}tc")) > 1:
            _valor(_celda(predio, 4, 1), fila.localidad or "")
    quien = next((persona for persona in _personas(fila) if persona.papel == "titular"), None)
    if len(tablas) > 7:
        _antefirma(_celda(tablas[7], 0, 0), [_nombre(quien), firma])
    if len(tablas) > 9:
        _llenar_recepcion(fila, _celda(tablas[0], 0, 0), _celda(tablas[4], 2, 2), None, _celda(tablas[9], 0, 0), None)
        _observaciones_en_lineas(raiz, fila.observaciones or "")


def _llenar_programa(tabla: ET.Element, fila: Solicitud) -> None:
    datos = dict(fila.datos_tecnicos or {})
    if fila.programa == "CC":
        _rellenar_guiones(_celda(tabla, 6, 0), [
            datos.get("superficie_total", ""),
            datos.get("maderable", ""),
            datos.get("navideno", ""),
            datos.get("reforestacion", ""),
        ])
    elif fila.programa == "PSA":
        _rellenar_guiones(_celda(tabla, 1, 0), [
            datos.get("superficie_estatal", ""),
            datos.get("anio_convenio", ""),
            datos.get("superficie_conafor", ""),
            datos.get("observaciones", ""),
        ])
    elif fila.programa == "RHF":
        _rellenar_guiones(_celda(tabla, 2, 1), [datos.get("superficie_total", "")])
        _rellenar_guiones(_celda(tabla, 3, 0), [
            datos.get("modalidad_uno", ""),
            datos.get("modalidad_dos", ""),
            datos.get("bosques_agua", ""),
            datos.get("preservacion_2023", ""),
            datos.get("preservacion_2024", ""),
            datos.get("preservacion_2025", ""),
        ])
    elif fila.programa == "PS":
        _rellenar_guiones(_celda(tabla, 4, 1), [datos.get("superficie_total", "")])
        _rellenar_guiones(_celda(tabla, 5, 0), [
            datos.get("comercial", ""),
            datos.get("maderable", ""),
            datos.get("navideno", ""),
            datos.get("agave", ""),
            datos.get("celulosico", ""),
            datos.get("dendroenergeticos", ""),
            datos.get("follaje", ""),
            datos.get("biocombustible", ""),
            datos.get("agroforestal", ""),
            datos.get("otros", ""),
            datos.get("mantenimiento_2023", ""),
            datos.get("mantenimiento_2024", ""),
            datos.get("mantenimiento_2025", ""),
            datos.get("anio_establecimiento", ""),
            datos.get("superficie_navidad", ""),
        ])


def _llenar_502(raiz: ET.Element, fila: Solicitud, persona: PersonaSolicitud, firma: str) -> None:
    tablas = _tablas(raiz)
    encabezado, datos, cierre = tablas[0], tablas[1], tablas[2]
    _valor(_celda(encabezado, 0, 0), fila.prefolio or fila.folio or "")
    refrendos = ", ".join(f"{item.anio}: {item.folio}" for item in fila.refrendos if (item.folio or "").strip())
    if refrendos:
        _valor(_celda(encabezado, 0, 1), refrendos)
    _valor(_celda(datos, 3, 1), persona.primer_apellido or "")
    _valor(_celda(datos, 5, 1), persona.segundo_apellido or "")
    _valor(_celda(datos, 7, 1), persona.nombre or "")
    _valor(_celda(datos, 8, 2), "")
    _valor(_celda(datos, 9, 1), _dia(persona.fecha_nacimiento))
    _valor(_celda(datos, 9, 4), "H" if persona.sexo == "Hombre" else "M" if persona.sexo == "Mujer" else "")
    _valor(_celda(datos, 9, 6), persona.estado_civil or "")
    _valor(_celda(datos, 11, 1), persona.grado_estudios or "")
    _valor(_celda(datos, 11, 2), "")
    _valor(_celda(datos, 13, 1), IDENTIFICACIONES.get(persona.tipo_identificacion, persona.tipo_identificacion or ""))
    _valor(_celda(datos, 13, 3), persona.folio_identificacion or "")
    _valor(_celda(datos, 15, 1), persona.nacionalidad or "")
    _valor(_celda(datos, 17, 1), persona.entidad_nacimiento or "")
    _valor(_celda(datos, 19, 1), persona.curp or "")
    _valor(_celda(datos, 21, 1), persona.telefono_fijo or "")
    _valor(_celda(datos, 21, 3), persona.celular or "")
    _valor(_celda(datos, 23, 1), persona.correo or "")
    _valor(_celda(datos, 25, 1), persona.red_social or "")
    _valor(_celda(datos, 29, 1), persona.calle or "")
    _valor(_celda(datos, 31, 1), persona.numero_exterior or "")
    _valor(_celda(datos, 31, 3), persona.numero_interior or "")
    _valor(_celda(datos, 33, 1), persona.entre_calles or "")
    _valor(_celda(datos, 33, 3), getattr(persona, "y_calle", "") or "")
    _valor(_celda(datos, 35, 1), persona.referencia_domicilio or "")
    _valor(_celda(datos, 35, 3), persona.colonia or "")
    _valor(_celda(datos, 37, 1), persona.localidad_domicilio or "")
    _valor(_celda(datos, 37, 3), persona.municipio_domicilio or "")
    _valor(_celda(datos, 39, 1), persona.entidad_domicilio or "")
    _valor(_celda(datos, 39, 3), persona.codigo_postal or "")
    _valor(_celda(cierre, 1, 0), _fecha(fila.entregado_en or fila.modificado_en))
    if persona.papel == "titular":
        _valor(_celda(cierre, 1, 2), lineas=[_nombre(persona), firma])


WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"


def _marcar_grupos(tablas: list[ET.Element], grupo: str) -> None:
    elegidos = {clave.strip() for clave in grupo.split(",") if clave.strip()}
    for ti, ri, ci, pi, clave in CAJAS_GRUPO:
        if clave not in elegidos or ti >= len(tablas):
            continue
        parrafos = _celda(tablas[ti], ri, ci).findall(f"{W}p")
        if pi < len(parrafos):
            _cruz(parrafos[pi])


def _cruz(parrafo: ET.Element) -> None:
    for ancla in parrafo.findall(f".//{WP}anchor"):
        for hijo in list(ancla):
            if hijo.tag.split("}")[-1].startswith("wrap") and not hijo.tag.endswith("wrapNone"):
                nuevo = ET.Element(f"{WP}wrapNone")
                indice = list(ancla).index(hijo)
                ancla.remove(hijo)
                ancla.insert(indice, nuevo)
    for cuerpo in parrafo.findall(f".//{WPS}bodyPr"):
        for lado in ("lIns", "tIns", "rIns", "bIns"):
            cuerpo.set(lado, "0")
        cuerpo.set("anchor", "ctr")
        cuerpo.set("anchorCtr", "1")
    for forma in parrafo.findall(f".//{WPS}wsp"):
        if forma.find(f"{WPS}txbx") is not None:
            continue
        caja = ET.Element(f"{WPS}txbx")
        contenido = ET.SubElement(caja, f"{W}txbxContent")
        contenido.append(_parrafo("X", "10"))
        cuerpo = forma.find(f"{WPS}bodyPr")
        hijos = list(forma)
        forma.insert(hijos.index(cuerpo) if cuerpo is not None else len(hijos), caja)


def _marcar_parentesis(celda: ET.Element) -> None:
    nodos = [nodo for nodo in celda.findall(f".//{W}t") if nodo.text]
    for indice, nodo in enumerate(nodos):
        if re.search(r"\(\s*\)", nodo.text):
            nodo.text = re.sub(r"\(\s*\)", "(X)", nodo.text, count=1)
            return
        if not nodo.text.rstrip().endswith("("):
            continue
        for siguiente in range(indice + 1, len(nodos)):
            if ")" not in nodos[siguiente].text:
                continue
            if siguiente == indice + 1:
                nodos[siguiente].text = "X" + nodos[siguiente].text[nodos[siguiente].text.find(")"):]
            else:
                nodos[indice + 1].text = "X"
                for medio in range(indice + 2, siguiente):
                    nodos[medio].text = ""
                resto = nodos[siguiente].text.split(")", 1)[1]
                nodos[siguiente].text = ")" + resto
            return


def _marcar_texto(celda: ET.Element, contiene: str, nuevo: str) -> None:
    for nodo in celda.findall(f".//{W}t"):
        if nodo.text and contiene in nodo.text:
            nodo.text = nuevo
            return


def _marcar_sino(celda: ET.Element, si: bool, tipo: str = "") -> None:
    for nodo in celda.findall(f".//{W}t"):
        texto = nodo.text or ""
        if "Si" in texto and "No" in texto:
            texto = re.sub(r"[ \t]{2,}", " ", texto)
            partes = re.split(r"(\(\s*\))", texto, maxsplit=2)
            if len(partes) >= 4:
                partes[1 if si else 3] = "(X)"
                nodo.text = "".join(partes)
        elif tipo and texto.startswith("Tipo"):
            nodo.text = re.sub(r"_+", f" {tipo}", texto, count=1)


def _con_espacio(texto: str, token: str, valor: str) -> str:
    indice = texto.find(token)
    if indice < 0:
        return texto
    antes = texto[indice - 1] if indice else ""
    despues = texto[indice + len(token)] if indice + len(token) < len(texto) else ""
    pieza = valor
    if antes and not antes.isspace():
        pieza = f" {pieza}"
    if despues and not despues.isspace():
        pieza = f"{pieza} "
    return texto.replace(token, pieza, 1)


def _rellenar_guiones(celda: ET.Element, valores: list[str]) -> None:
    piezas: list[tuple[ET.Element, str, bool]] = []
    for nodo in celda.findall(f".//{W}t"):
        texto = nodo.text or ""
        if not texto:
            continue
        cursor = 0
        hubo = False
        for coincidencia in re.finditer(r"_+", texto):
            hubo = True
            if coincidencia.start() > cursor:
                piezas.append((nodo, texto[cursor:coincidencia.start()], False))
            piezas.append((nodo, coincidencia.group(0), True))
            cursor = coincidencia.end()
        if cursor < len(texto):
            piezas.append((nodo, texto[cursor:], False))
        elif not hubo:
            piezas.append((nodo, texto, False))
    grupos: list[list[tuple[ET.Element, str, bool]]] = []
    actual: list[tuple[ET.Element, str, bool]] = []
    for pieza in piezas:
        if pieza[2]:
            actual.append(pieza)
        elif actual:
            grupos.append(actual)
            actual = []
    if actual:
        grupos.append(actual)
    for grupo, valor in zip(grupos, valores):
        limpio = str(valor or "").strip()
        if not limpio:
            continue
        nodo, token, _ = grupo[0]
        nodo.text = _con_espacio(nodo.text or "", token, limpio)
        for extra_nodo, extra_token, _ in grupo[1:]:
            extra_nodo.text = (extra_nodo.text or "").replace(extra_token, "", 1)


def _personas(fila: Solicitud):
    orden = ["titular", "secretaria", "tesoreria", "segunda"]
    vivas = [persona for persona in fila.personas if persona.papel != "denominacion" and not persona.papel.startswith("anterior_") and (persona.nombre or "").strip()]
    return sorted(vivas, key=lambda persona: orden.index(persona.papel) if persona.papel in orden else len(orden))


def _nombre(persona: PersonaSolicitud | None) -> str:
    if persona is None:
        return ""
    return " ".join(parte for parte in (persona.nombre, persona.primer_apellido, persona.segundo_apellido) if parte and parte.strip())


def _dia(valor: date | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _fecha(valor: datetime | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else ""


def _tablas(raiz: ET.Element) -> list[ET.Element]:
    return raiz.findall(f".//{W}tbl")


def _filas(tabla: ET.Element) -> list[ET.Element]:
    return tabla.findall(f"{W}tr")


def _celda(tabla: ET.Element, renglon: int, columna: int) -> ET.Element:
    return _filas(tabla)[renglon].findall(f"{W}tc")[columna]


def _parrafo(texto: str, tamano: str = TAMANO) -> ET.Element:
    parrafo = ET.Element(f"{W}p")
    propiedades = ET.SubElement(parrafo, f"{W}pPr")
    alineacion = ET.SubElement(propiedades, f"{W}jc")
    alineacion.set(f"{W}val", "center")
    espacio = ET.SubElement(propiedades, f"{W}spacing")
    espacio.set(f"{W}before", "0")
    espacio.set(f"{W}after", "0")
    corrida = ET.SubElement(parrafo, f"{W}r")
    estilo = ET.SubElement(corrida, f"{W}rPr")
    fuentes = ET.SubElement(estilo, f"{W}rFonts")
    fuentes.set(f"{W}ascii", FUENTE)
    fuentes.set(f"{W}hAnsi", FUENTE)
    fuentes.set(f"{W}cs", FUENTE)
    color = ET.SubElement(estilo, f"{W}color")
    color.set(f"{W}val", "000000")
    for etiqueta in ("sz", "szCs"):
        nodo = ET.SubElement(estilo, f"{W}{etiqueta}")
        nodo.set(f"{W}val", tamano)
    letra = ET.SubElement(corrida, f"{W}t")
    letra.set(f"{XML}space", "preserve")
    letra.text = texto
    return parrafo


def _valor(celda: ET.Element, texto: str = "", lineas: list[str] | None = None) -> None:
    dibujos = [nodo for nodo in celda.iter() if nodo.tag in (f"{W}drawing", f"{W}pict")]
    for dibujo in dibujos:
        for nodo in celda.iter():
            if dibujo in list(nodo):
                nodo.remove(dibujo)
                break
    for parrafo in list(celda.findall(f"{W}p")):
        celda.remove(parrafo)
    contenidos = [linea for linea in (lineas if lineas is not None else [texto]) if linea]
    for linea in contenidos or [""]:
        celda.append(_parrafo(linea))
    propiedades = celda.find(f"{W}tcPr")
    if propiedades is None:
        propiedades = ET.Element(f"{W}tcPr")
        celda.insert(0, propiedades)
    alineacion = propiedades.find(f"{W}vAlign")
    if alineacion is None:
        alineacion = ET.SubElement(propiedades, f"{W}vAlign")
    alineacion.set(f"{W}val", "center")


def _anotar(celda: ET.Element, lineas: list[str]) -> None:
    for linea in lineas:
        if linea:
            celda.append(_parrafo(linea))


def _plano(nodo: ET.Element) -> str:
    return "".join((item.text or "") for item in nodo.findall(f".//{W}t"))


def _cortar(texto: str, ancho: int = 90) -> list[str]:
    palabras = texto.split()
    lineas: list[str] = []
    actual = ""
    for palabra in palabras:
        propuesta = f"{actual} {palabra}".strip()
        if actual and len(propuesta) > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = propuesta
    if actual:
        lineas.append(actual)
    return lineas or [texto]


def _escribir_en(parrafo: ET.Element, texto: str) -> None:
    for hijo in list(parrafo):
        if hijo.tag != f"{W}pPr":
            parrafo.remove(hijo)
    nuevo = _parrafo(texto)
    for hijo in list(nuevo):
        if hijo.tag != f"{W}pPr":
            parrafo.append(hijo)


def _observaciones_en_lineas(raiz: ET.Element, texto: str) -> None:
    limpio = " ".join(texto.split())
    if not limpio:
        return
    cuerpo = raiz.find(f"{W}body")
    if cuerpo is None:
        return
    hijos = list(cuerpo)
    inicio = next((indice for indice, hijo in enumerate(hijos) if hijo.tag == f"{W}p" and "Observaciones a los documentos" in _plano(hijo)), None)
    if inicio is None:
        return
    destinos = []
    for hijo in hijos[inicio:]:
        if hijo.tag != f"{W}p":
            if destinos:
                break
            continue
        if "____" in _plano(hijo):
            destinos.append(hijo)
        elif destinos:
            break
    trozos = _cortar(limpio)
    if len(trozos) > len(destinos) and destinos:
        trozos = trozos[: len(destinos) - 1] + [" ".join(trozos[len(destinos) - 1 :])]
    for parrafo, trozo in zip(destinos, trozos):
        _escribir_en(parrafo, trozo)


def _llenar_recepcion(fila: Solicitud, fecha_celda: ET.Element | None, recibio_celda: ET.Element | None, visita_celda: ET.Element | None, firma_celda: ET.Element | None, sello_celda: ET.Element | None = None) -> None:
    recibido = (fila.quien_recibio or "").strip()
    if not (recibido or fila.fecha_recepcion or fila.fecha_visita or (fila.observaciones or "").strip()):
        return
    if fila.fecha_recepcion and fecha_celda is not None:
        _valor(fecha_celda, _dia(fila.fecha_recepcion))
    delegacion = (fila.delegacion or "").strip()
    oficina = f"Delegación {delegacion}" if delegacion else ""
    firma = [linea for linea in (recibido, oficina, _dia(fila.fecha_recepcion)) if linea]
    if firma and recibio_celda is not None:
        _antefirma(recibio_celda, firma)
    if recibido and firma_celda is not None:
        _antefirma(firma_celda, [linea for linea in (recibido, oficina) if linea])
    if firma and sello_celda is not None:
        _anotar(sello_celda, firma)
    visita = [linea for linea in ((fila.nombre_predio or fila.lugar_visita or "").strip(), _dia(fila.fecha_visita)) if linea]
    if not visita:
        return
    if visita_celda is not None:
        _anotar(visita_celda, visita)
    elif recibio_celda is not None:
        _anotar(recibio_celda, visita)


def _antefirma(celda: ET.Element, lineas: list[str]) -> None:
    ancla = celda.find(f"{W}p")
    indice = list(celda).index(ancla) if ancla is not None else len(list(celda))
    for linea in [item for item in lineas if item]:
        celda.insert(indice, _parrafo(linea))
        indice += 1


def _abrir(ruta: Path) -> ET.Element:
    with zipfile.ZipFile(ruta) as paquete:
        xml = paquete.read("word/document.xml")
    for prefijo, uri in re.findall(br'xmlns:([A-Za-z0-9]+)="([^"]+)"', xml):
        ET.register_namespace(prefijo.decode(), uri.decode())
    return ET.fromstring(xml)


def _empalmar(original: str, raiz: ET.Element, etiqueta: str) -> bytes:
    cuerpo = ET.tostring(raiz, encoding="unicode")
    if cuerpo.startswith("<?xml"):
        cuerpo = cuerpo.split("?>", 1)[1].lstrip()
    inicio = original.find(f"<{etiqueta}")
    fin = original.find(">", inicio)
    apertura = original[inicio:fin]
    declarados = set(re.findall(r"xmlns:([A-Za-z0-9]+)=", apertura))
    extras = []
    for declaracion in re.findall(r'xmlns:[A-Za-z0-9]+="[^"]+"', original):
        prefijo = declaracion.split("=", 1)[0].split(":")[1]
        if prefijo not in declarados:
            extras.append(declaracion)
            declarados.add(prefijo)
    if extras:
        apertura += " " + " ".join(extras)
    cuerpo = apertura + ">" + cuerpo[cuerpo.find(">") + 1:]
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n' + cuerpo).encode("utf-8")


def _es_separador(parrafo: ET.Element) -> bool:
    if parrafo.find(f".//{W}drawing") is not None or parrafo.find(f".//{W}pict") is not None:
        return False
    if "".join((nodo.text or "") for nodo in parrafo.findall(f".//{W}t")).strip():
        return False
    espacio = parrafo.find(f"{W}pPr/{W}spacing")
    if espacio is None:
        return False
    linea = espacio.get(f"{W}line")
    return (espacio.get(f"{W}lineRule") or "auto") == "auto" and linea is not None and linea.isdigit() and int(linea) <= 40


def _compactar_parte(xml: bytes) -> bytes:
    original = xml.decode("utf-8")
    for prefijo, uri in re.findall(r'xmlns:([A-Za-z0-9]+)="([^"]+)"', original):
        ET.register_namespace(prefijo, uri)
    raiz = ET.fromstring(xml)
    parrafos = [hijo for hijo in list(raiz) if hijo.tag == f"{W}p"]
    quitar = [parrafo for parrafo in parrafos if _es_separador(parrafo)]
    if len(quitar) == len(parrafos) and quitar:
        quitar = quitar[:-1]
    if not quitar:
        return xml
    for parrafo in quitar:
        raiz.remove(parrafo)
    etiqueta = raiz.tag.split("}")[-1]
    return _empalmar(original, raiz, f"w:{etiqueta}")


def _guardar(plantilla: Path, raiz: ET.Element) -> bytes:
    with zipfile.ZipFile(plantilla) as origen:
        original = origen.read("word/document.xml").decode("utf-8")
    nuevo = _empalmar(original, raiz, "w:document")
    salida = BytesIO()
    with zipfile.ZipFile(plantilla) as origen, zipfile.ZipFile(salida, "w") as destino:
        for info in origen.infolist():
            datos = origen.read(info.filename)
            if info.filename == "word/document.xml":
                datos = nuevo
            elif info.filename.startswith("word/header") or info.filename.startswith("word/footer"):
                datos = _compactar_parte(datos)
            destino.writestr(info, datos)
    return salida.getvalue()


def _anexar(base: ET.Element, extra: ET.Element) -> None:
    cuerpo = base.find(f"{W}body")
    seccion = cuerpo.find(f"{W}sectPr")
    indice = list(cuerpo).index(seccion) if seccion is not None else len(list(cuerpo))
    salto = ET.Element(f"{W}p")
    corrida = ET.SubElement(salto, f"{W}r")
    marca = ET.SubElement(corrida, f"{W}br")
    marca.set(f"{W}type", "page")
    cuerpo.insert(indice, salto)
    indice += 1
    for hijo in list(extra.find(f"{W}body")):
        if hijo.tag == f"{W}sectPr":
            continue
        clon = ET.fromstring(ET.tostring(hijo))
        cuerpo.insert(indice, clon)
        indice += 1
