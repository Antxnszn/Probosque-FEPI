"""Generación de los PDF del cierre: pagos, predio y expediente administrativo."""

import textwrap
from decimal import Decimal

from app.general.geometria import vertices_de
from app.general.informe_visita import TITULOS as TITULOS_VISITA
from app.general.superficie_solicitud import resumen_superficie
from app.infraestructura.documentos.acuse import PROGRAMAS, _ensamblar, _escapar, _pdf
from app.infraestructura.documentos.formato_501 import TECNICOS, TIPOS as TIPOS_PERSONA
from app.infraestructura.mapa_predio import ALTO, ANCHO, jpeg_mapa

RESULTADOS_SUPERFICIE = {
    "deficit": "La superficie comprobada es menor que la declarada",
    "coincidente": "La superficie comprobada coincide con la declarada",
    "excedente": "La superficie comprobada es mayor que la declarada",
    "pendiente": "Sin superficie comprobada",
    "no_comparable": "Sin superficie declarada para comparar",
}
VALORES_VISITA = {
    "si": "Sí", "no": "No", "no_aplica": "No aplica", "sin_determinar": "Sin determinar",
    "permanente": "Río o arroyo permanente", "intermitente": "Presa, lago, laguna, bordo o corriente intermitente",
    "ninguno": "Ninguno", "templada": "Templada", "calida": "Cálida",
}
TERRENOS = {
    "maderable": "Plantación maderable", "navideno": "Plantación navideña", "reforestacion": "Reforestación",
    "templado": "Bosque templado", "tropical": "Bosque tropical caducifolio", "semiarida": "Vegetación semiárida",
    "preservacion_2023": "Preservación 2023", "preservacion_2024": "Preservación 2024", "preservacion_2025": "Preservación 2025",
    "mantenimiento_2023": "Mantenimiento 2023", "mantenimiento_2024": "Mantenimiento 2024", "mantenimiento_2025": "Mantenimiento 2025",
}
ZONAS = {"templada": "zona templada", "semiarida": "zona semiárida", "tropical": "bosque tropical caducifolio", "calida": "zona cálida"}


def linea(tamano: int, texto: str) -> tuple[int, str]:
    return tamano, " ".join(texto.split())[:110]


def dinero(texto: str) -> str:
    try:
        numero = Decimal(str(texto))
    except Exception:
        return texto
    return f"${numero:,.2f}"


def envolver(tamano: int, texto: str) -> list[tuple[int, str]]:
    limpio = " ".join(str(texto).split())
    return [(tamano, parte) for parte in (textwrap.wrap(limpio, 90) or [""])]


def fecha_texto(valor) -> str:
    texto = str(valor or "")[:10]
    if len(texto) == 10 and texto[4] == "-" and texto[7] == "-":
        return f"{texto[8:10]}/{texto[5:7]}/{texto[0:4]}"
    return texto


def puntos_predio(fila) -> list[tuple[float, float]]:
    return [(float(punto["lng"]), float(punto["lat"])) for punto in vertices_de(fila.wkt)]


def pagos(fila) -> list[tuple[int, str]]:
    lineas = [
        linea(16, "Expediente de pagos"),
        linea(11, ""),
        linea(11, f"{PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        linea(11, f"Persona: {fila.nombre_solicitante}. Predio: {fila.nombre_predio or 'sin predio'}."),
        linea(11, "El contrato de adhesión está en el expediente."),
        linea(11, ""),
    ]
    avisos = [pedido for pedido in sorted(fila.pedidos, key=lambda item: item.orden) if pedido.estado == "avisado"]
    for pedido in avisos:
        cual = "Primera" if pedido.orden == 1 else "Segunda"
        fecha = pedido.fecha_aviso.isoformat() if pedido.fecha_aviso else "sin fecha"
        lineas.append(linea(11, f"{cual} ministración avisada. {fecha}. {pedido.porcentaje} %. Monto {pedido.monto}."))
    if not avisos:
        for entrega in fila.entregas:
            lineas.append(linea(11, f"{entrega.fecha.isoformat()}. {entrega.tipo}. Monto {entrega.monto}."))
    if fila.reintegro is not None and fila.reintegro.deposito_en:
        lineas.append(linea(11, f"Reintegro depositado. {fila.reintegro.deposito_en.isoformat()}. Monto {fila.reintegro.monto}."))
    if len(lineas) == 6:
        lineas.append(linea(11, "Sin aviso de ministración."))
    return lineas


def predio_texto(fila) -> list[tuple[int, str]]:
    resumen = resumen_superficie(fila)
    informe = fila.informe_visita or {}
    datos = informe.get("datos") or {}
    dictamen = dict((fila.validacion_superficie or {}).get("dictamen_superficie") or {})
    lineas = [
        *envolver(16, "Expediente del predio"),
        (11, ""),
        *envolver(11, f"{PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        *envolver(11, f"Persona: {fila.nombre_solicitante}. Tipo: {TIPOS_PERSONA.get(fila.tipo, fila.tipo)}."),
        *envolver(11, f"Predio: {fila.nombre_predio or 'sin predio'}."),
        *envolver(11, f"Municipio: {fila.municipio or 'sin municipio'}. Localidad: {fila.localidad or 'sin localidad'}."),
        *envolver(11, f"Delegación: {fila.delegacion}."),
        (11, ""),
        *envolver(12, "Visita técnica"),
    ]
    if resumen.get("declarada"):
        lineas.extend(envolver(11, f"Superficie declarada: {resumen['declarada']} ha."))
    if resumen.get("geografica"):
        lineas.extend(envolver(11, f"Superficie del polígono de la visita: {resumen['geografica']} ha."))
    elif fila.wkt:
        lineas.extend(envolver(11, f"Superficie del polígono de la visita: {fila.superficie_ha} ha."))
    if resumen.get("comprobada"):
        lineas.extend(envolver(11, f"Superficie comprobada: {resumen['comprobada']} ha."))
    if resumen.get("resultado"):
        lineas.extend(envolver(11, RESULTADOS_SUPERFICIE.get(resumen["resultado"], resumen["resultado"])))
    if resumen.get("observaciones"):
        lineas.extend(envolver(11, f"Observaciones de la visita: {resumen['observaciones']}."))
    if resumen.get("fecha_validacion"):
        lineas.extend(envolver(11, f"Fecha de la validación: {fecha_texto(resumen['fecha_validacion'])}."))
    if dictamen.get("superficie_factible"):
        lineas.extend(envolver(11, f"Superficie factible del dictamen: {dictamen['superficie_factible']} ha."))
    if dictamen.get("justificacion"):
        lineas.extend(envolver(11, f"Justificación del dictamen: {dictamen['justificacion']}."))
    if dictamen.get("fecha_dictamen"):
        lineas.extend(envolver(11, f"Fecha del dictamen de superficie: {fecha_texto(dictamen['fecha_dictamen'])}."))
    if informe.get("fecha_visita") or informe.get("tecnico"):
        lineas.extend(
            envolver(
                11,
                f"Fecha de la visita: {fecha_texto(informe.get('fecha_visita')) or 'sin fecha'}. Técnico: {informe.get('tecnico') or 'sin nombre'}.",
            )
        )
    terrenos = []
    for clave, titulo in TECNICOS.get(fila.programa, []):
        valor = (fila.datos_tecnicos or {}).get(clave)
        if valor in (None, "", "0", "0.0", 0, 0.0):
            continue
        terrenos.append(f"{titulo}: {VALORES_VISITA.get(str(valor), str(valor))}")
    if terrenos:
        lineas.append((11, ""))
        lineas.extend(envolver(12, "Terreno registrado"))
        for texto in terrenos:
            lineas.extend(envolver(11, texto))
    if datos:
        lineas.append((11, ""))
        lineas.extend(envolver(12, "Datos del terreno en la visita"))
        for clave, valor in datos.items():
            if clave == "tramos" and isinstance(valor, list):
                for tramo in valor:
                    if not isinstance(tramo, dict):
                        continue
                    medidas = []
                    if tramo.get("densidad") not in (None, ""):
                        medidas.append(f"densidad {tramo['densidad']} %")
                    if tramo.get("edad") not in (None, ""):
                        medidas.append(f"edad {tramo['edad']} años")
                    if tramo.get("cobertura") not in (None, ""):
                        medidas.append(f"cobertura {tramo['cobertura']} %")
                    if tramo.get("sobrevivencia") not in (None, ""):
                        medidas.append(f"sobrevivencia {tramo['sobrevivencia']} %")
                    terreno = TERRENOS.get(tramo.get("concepto"), tramo.get("concepto"))
                    zona = ZONAS.get(tramo.get("zona") or "")
                    frase = (
                        f"{terreno}, {zona}: {', '.join(medidas) or 'sin medidas'}"
                        if zona
                        else f"{terreno}: {', '.join(medidas) or 'sin medidas'}"
                    )
                    lineas.extend(envolver(11, frase))
                continue
            texto = ", ".join(str(parte) for parte in valor) if isinstance(valor, list) else VALORES_VISITA.get(str(valor), str(valor))
            lineas.extend(envolver(11, f"{TITULOS_VISITA.get(clave, clave)}: {texto}"))
    if informe.get("observaciones"):
        lineas.extend(envolver(11, f"Observaciones del informe: {informe['observaciones']}."))
    if fila.reintegro is not None and fila.reintegro.superficie_acreditada is not None:
        lineas.extend(envolver(11, f"Superficie acreditada en el cierre: {fila.reintegro.superficie_acreditada:g} ha."))
    puntos = puntos_predio(fila)
    lineas.append((11, ""))
    lineas.extend(envolver(12, "Polígono del shapefile"))
    if puntos:
        lineas.extend(
            envolver(
                11,
                f"La hoja siguiente muestra el polígono sobre el mapa del llenado. El contorno claro es el municipio y el polígono verde es el predio. Tiene {len(puntos)} vértices, en WGS 84. El archivo de origen es predio.shp, con su .shx y su .dbf.",
            )
        )
        if len(puntos) <= 12:
            for indice, (lon, lat) in enumerate(puntos, start=1):
                lineas.extend(envolver(11, f"Vértice {indice}: {lon:.6f}, {lat:.6f}."))
    else:
        lineas.extend(envolver(11, "La visita no dejó polígono."))
    return lineas


def dibujo_poligono(puntos: list[tuple[float, float]]) -> str:
    izquierda, abajo, ancho, alto = 72, 150, 468, 430
    longitudes = [punto[0] for punto in puntos]
    latitudes = [punto[1] for punto in puntos]
    minimo_x, maximo_x = min(longitudes), max(longitudes)
    minimo_y, maximo_y = min(latitudes), max(latitudes)
    escala = min(ancho / max(maximo_x - minimo_x, 1e-9), alto / max(maximo_y - minimo_y, 1e-9)) * 0.82
    centro_x = (minimo_x + maximo_x) / 2
    centro_y = (minimo_y + maximo_y) / 2
    origen_x = izquierda + ancho / 2
    origen_y = abajo + alto / 2

    def plano(lon: float, lat: float) -> tuple[float, float]:
        return origen_x + (lon - centro_x) * escala, origen_y + (lat - centro_y) * escala

    coords = [plano(lon, lat) for lon, lat in puntos]
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    trazos = [f"{coords[0][0]:.2f} {coords[0][1]:.2f} m"]
    trazos.extend(f"{x:.2f} {y:.2f} l" for x, y in coords[1:])
    return (
        "q\n0.75 w\n0.75 0.75 0.75 RG\n72 150 468 430 re\nS\n"
        "0.89 0.95 0.90 rg\n0.18 0.44 0.28 RG\n1.6 w\n"
        + "\n".join(trazos)
        + "\nh\nB\nQ"
    )


def pdf_predio(fila) -> bytes:
    paginas: list[bytes] = []
    actual = ["BT"]
    y = 740
    for tamano, texto in predio_texto(fila):
        alto = 14 if not texto else tamano + 8
        if y - alto < 56 and len(actual) > 1:
            actual.append("ET")
            paginas.append("\n".join(actual).encode("latin-1", errors="replace"))
            actual = ["BT"]
            y = 740
        if texto:
            actual.append(f"/F1 {tamano} Tf")
            actual.append(f"1 0 0 1 56 {y} Tm")
            actual.append(f"({_escapar(texto)}) Tj")
            y -= tamano + 8
        else:
            y -= 14
    if len(actual) > 1:
        actual.append("ET")
        paginas.append("\n".join(actual).encode("latin-1", errors="replace"))
    puntos = puntos_predio(fila)
    jpeg = jpeg_mapa(puntos, fila.municipio or "") if puntos else None
    if puntos:
        if jpeg:
            hoja = (
                f"BT\n/F1 16 Tf\n1 0 0 1 56 740 Tm\n({_escapar('Polígono del shapefile de la visita')}) Tj\n"
                f"/F1 9 Tf\n1 0 0 1 56 118 Tm\n({_escapar('Mapa del llenado. El contorno claro es el municipio. © OpenStreetMap.')}) Tj\nET\n"
                "q\n500 0 0 333.33 56 150 cm\n/Im1 Do\nQ"
            )
        else:
            hoja = (
                f"BT\n/F1 16 Tf\n1 0 0 1 56 740 Tm\n({_escapar('Polígono del shapefile de la visita')}) Tj\nET\n"
                + dibujo_poligono(puntos)
            )
        paginas.append(hoja.encode("latin-1", errors="replace"))
    if not paginas:
        paginas.append(b"BT\n/F1 12 Tf\n1 0 0 1 56 740 Tm\n(Sin contenido) Tj\nET")
    fuente = 3 + len(paginas) * 2
    hijos = " ".join(f"{3 + indice * 2} 0 R" for indice in range(len(paginas)))
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{hijos}] /Count {len(paginas)} >>".encode(),
    ]
    for indice, flujo in enumerate(paginas):
        pagina = 3 + indice * 2
        recursos = f"/Font << /F1 {fuente} 0 R >>"
        if jpeg and indice == len(paginas) - 1:
            recursos += f" /XObject << /Im1 {fuente + 1} 0 R >>"
        objetos.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {pagina + 1} 0 R /Resources << {recursos} >> >> >>".encode()
        )
        objetos.append(b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream")
    objetos.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    if jpeg:
        objetos.append(
            f"<< /Type /XObject /Subtype /Image /Width {ANCHO} /Height {ALTO} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpeg)} >>\nstream\n".encode()
            + jpeg
            + b"\nendstream"
        )
    return _ensamblar(objetos)


def administrativo(fila) -> list[tuple[int, str]]:
    resolucion = fila.resolucion.resultado if fila.resolucion is not None else "sin resolución"
    lineas = [
        linea(16, "Expediente administrativo"),
        linea(11, ""),
        linea(11, f"{fila.nombre_solicitante}. {PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        linea(11, f"Recepción: {fila.quien_recibio or 'sin registro'}. {fila.fecha_recepcion.isoformat() if fila.fecha_recepcion else 'sin fecha'}."),
        linea(11, f"Dictamen jurídico: {fila.dictamen_juridico or 'sin dictamen'}. Dictamen técnico: {fila.dictamen_tecnico or 'sin dictamen'}."),
        linea(11, f"Resolución: {resolucion}. Informe: {fila.informe_marca or 'sin marca'}."),
    ]
    if fila.reintegro is not None and fila.reintegro.acuerdo:
        lineas.append(linea(11, f"Acuerdo {fila.reintegro.acuerdo}. Resultado del apoyo: {fila.cierre_tipo}."))
    else:
        lineas.append(linea(11, f"Resultado del apoyo: {fila.cierre_tipo}."))
    return lineas


def pdf_pagos(fila) -> bytes:
    return _pdf(pagos(fila))


def pdf_administrativo(fila) -> bytes:
    return _pdf(administrativo(fila))
