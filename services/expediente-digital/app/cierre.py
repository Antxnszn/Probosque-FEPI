"""Cierre del apoyo, los tres expedientes, la queja y los conteos de UIPPE."""

import textwrap
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.acuse import PROGRAMAS, _ensamblar, _escapar, _pdf
from app.actor import actor, exige
from app.db import sesion
from app.integraciones.formalizacion import planes_de_pago
from app.integraciones.metricas import evaluar_cierres, indicadores as calcular_indicadores
from app.formato_501 import TECNICOS, TIPOS as TIPOS_PERSONA
from app.persistencia.solicitudes import CARGA, fila_de
from app.formalizacion import acceso_seguimiento, guardar_archivo
from app.general.geometria import vertices_de
from app.informe_visita import TITULOS as TITULOS_VISITA
from app.modelos import Queja, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import _cierre, marcar, serializar
from app.general.periodo import CIERRE_ARCHIVOS, en_periodo
from app.general.reintegro import CAUSAS
from app.general.superficie import hectareas as superficie_pago
from app.programas.periodo import paquete_listo, periodo_de
from app.superficie import resumen_superficie

router = APIRouter(prefix="/interno/v1", tags=["cierre"])
TIPOS = {"cierre", "terminacion", "reintegro"}


def _acceso_archivo(quien: dict) -> None:
    exige(quien, {"gestion_documental", "uippe"})


def _linea(tamano: int, texto: str) -> tuple[int, str]:
    return tamano, " ".join(texto.split())[:110]


def _dinero(texto: str) -> str:
    try:
        numero = Decimal(str(texto))
    except Exception:
        return texto
    return f"${numero:,.2f}"


def resultados_archivo(filas) -> dict[int, str]:
    # El cierre histórico se calcula sin las marcas de publicación (H03).
    con_avisos = [fila for fila in filas if any(p.estado == "avisado" for p in fila.pedidos)
                  and not (fila.reintegro and fila.reintegro.deposito_en)]
    planes = planes_de_pago(con_avisos, {})
    datos = []
    for fila in filas:
        depositado = bool(fila.reintegro and fila.reintegro.deposito_en)
        avisados = [pedido.orden for pedido in fila.pedidos if pedido.estado == "avisado"]
        datos.append({
            "referencia": fila.id, "programa": fila.programa, "estado": fila.estado,
            "cerrado": bool(fila.cierre_tipo), "en_periodo": en_periodo(fila), "depositado": depositado,
            "informe_completo": fila.informe_marca == "completo", "paquete_listo": paquete_listo(fila),
            "pedidos": len(fila.pedidos), "avisados": avisados,
            "requiere_segunda": planes[fila.id].requiere_segunda if fila.id in planes else False,
        })
    return evaluar_cierres(datos)


def resultado_archivo(fila: Solicitud) -> str:
    return resultados_archivo([fila])[fila.id]


def _resumen(fila: Solicitud, resultado: str) -> str:
    if resultado == "reintegro" and fila.reintegro is not None:
        return f"Depósito registrado. {_dinero(fila.reintegro.monto)}."
    if any(pedido.orden == 2 and pedido.estado == "avisado" for pedido in fila.pedidos):
        return "Paquete completo. Segunda ministración avisada."
    return "Paquete completo. Ministración avisada."


def _fecha_pase(fila: Solicitud) -> str:
    documento = next((item for item in fila.documentos if item.clase == "expediente_pagos"), None)
    if documento is None or documento.creado_en is None:
        return ""
    return documento.creado_en.date().isoformat()


def _documentos_programa(fila: Solicitud) -> str:
    politica = periodo_de(fila.programa)
    titulos = [titulo for _, _, titulo in (*politica.informe, *politica.delegacion)]
    if not titulos:
        return ""
    return f" Documentos de este programa: {'; '.join(titulos)}."


def _notas(fila: Solicitud) -> dict[str, str]:
    if fila.cierre_tipo == "reintegro" and fila.reintegro is not None:
        pagos = f"Primera ministración avisada y reintegro depositado de {_dinero(fila.reintegro.monto)}."
        asignada = superficie_pago(fila)
        predio = "Predio, municipio, delegación y superficie acreditada."
        if fila.reintegro.superficie_acreditada is not None and asignada is not None:
            predio = f"Predio, municipio, delegación, {asignada:g} ha asignadas y {fila.reintegro.superficie_acreditada:g} ha acreditadas."
        elif fila.reintegro.superficie_acreditada is not None:
            predio = f"Predio, municipio, delegación y {fila.reintegro.superficie_acreditada:g} ha acreditadas."
        administrativo = f"Recepción, dictámenes, resolución y resultado de reintegro. {_documentos_programa(fila)}"
        if fila.reintegro.acuerdo:
            administrativo = f"Recepción, dictámenes, resolución, acuerdo {fila.reintegro.acuerdo} y resultado de reintegro. {_documentos_programa(fila)}"
        return {"pagos": pagos, "predio": predio, "administrativo": administrativo}
    pagos = "Primera y segunda ministración avisadas." if any(pedido.orden == 2 and pedido.estado == "avisado" for pedido in fila.pedidos) else "Ministración avisada."
    return {
        "pagos": pagos,
        "predio": "Predio, visita técnica y polígono del shapefile.",
        "administrativo": f"Recepción, dictámenes, resolución, paquete completo y resultado de cierre.{_documentos_programa(fila)}",
    }


def _hechos(fila: Solicitud) -> list[dict]:
    hechos: list[dict] = []
    if fila.reintegro is not None and fila.reintegro.deposito_en:
        caso = fila.reintegro
        hechos.append({"etiqueta": "Hallazgo", "valor": CAUSAS.get(caso.causa, caso.causa)})
        if caso.acuerdo:
            hechos.append({"etiqueta": "Acuerdo", "valor": caso.acuerdo})
        hechos.append({"etiqueta": "Depósito", "valor": f"{caso.deposito_en.isoformat()} · {_dinero(caso.monto)}"})
        hechos.append({"etiqueta": "Segunda ministración", "valor": "No se pidió"})
        return hechos
    if fila.aviso_termino:
        hechos.append({"etiqueta": "Aviso de término", "valor": fila.aviso_termino.isoformat()})
    verificacion = next((visita for visita in fila.visitas if visita.cierre), None)
    if verificacion is not None:
        hechos.append({"etiqueta": "Minuta de verificación", "valor": verificacion.fecha.isoformat()})
    if fila.informe_marca == "completo":
        hechos.append({"etiqueta": "Paquete", "valor": "Completo"})
    for pedido in sorted(fila.pedidos, key=lambda item: item.orden):
        if pedido.estado != "avisado":
            continue
        hechos.append({"etiqueta": "Primera ministración" if pedido.orden == 1 else "Segunda ministración", "valor": "Avisada"})
    if not hechos and superficie_pago(fila) is not None:
        hechos.append({"etiqueta": "Superficie", "valor": f"{superficie_pago(fila):g} ha"})
    return hechos


def _linea_caso(fila: Solicitud) -> str:
    programa = PROGRAMAS.get(fila.programa, fila.programa)
    texto = f"{fila.nombre_predio or 'Sin predio'} · {programa} · {fila.delegacion}"
    if fila.reintegro is not None and fila.reintegro.superficie_acreditada is not None:
        asignada = superficie_pago(fila)
        if asignada is not None:
            return f"{texto} · {fila.reintegro.superficie_acreditada:g} ha de {asignada:g} ha"
    return texto


def _pagos(fila: Solicitud) -> list[tuple[int, str]]:
    lineas = [
        _linea(16, "Expediente de pagos"),
        _linea(11, ""),
        _linea(11, f"{PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        _linea(11, f"Persona: {fila.nombre_solicitante}. Predio: {fila.nombre_predio or 'sin predio'}."),
        _linea(11, "El contrato de adhesión está en el expediente."),
        _linea(11, ""),
    ]
    avisos = [pedido for pedido in sorted(fila.pedidos, key=lambda item: item.orden) if pedido.estado == "avisado"]
    for pedido in avisos:
        cual = "Primera" if pedido.orden == 1 else "Segunda"
        fecha = pedido.fecha_aviso.isoformat() if pedido.fecha_aviso else "sin fecha"
        lineas.append(_linea(11, f"{cual} ministración avisada. {fecha}. {pedido.porcentaje} %. Monto {pedido.monto}."))
    if not avisos:
        for entrega in fila.entregas:
            lineas.append(_linea(11, f"{entrega.fecha.isoformat()}. {entrega.tipo}. Monto {entrega.monto}."))
    if fila.reintegro is not None and fila.reintegro.deposito_en:
        lineas.append(_linea(11, f"Reintegro depositado. {fila.reintegro.deposito_en.isoformat()}. Monto {fila.reintegro.monto}."))
    if len(lineas) == 6:
        lineas.append(_linea(11, "Sin aviso de ministración."))
    return lineas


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


def _envolver(tamano: int, texto: str) -> list[tuple[int, str]]:
    limpio = " ".join(str(texto).split())
    return [(tamano, parte) for parte in (textwrap.wrap(limpio, 90) or [""])]


def _fecha_texto(valor) -> str:
    texto = str(valor or "")[:10]
    if len(texto) == 10 and texto[4] == "-" and texto[7] == "-":
        return f"{texto[8:10]}/{texto[5:7]}/{texto[0:4]}"
    return texto


def _puntos_predio(fila: Solicitud) -> list[tuple[float, float]]:
    return [(float(punto["lng"]), float(punto["lat"])) for punto in vertices_de(fila.wkt)]


def _predio(fila: Solicitud) -> list[tuple[int, str]]:
    resumen = resumen_superficie(fila)
    informe = fila.informe_visita or {}
    datos = informe.get("datos") or {}
    dictamen = dict((fila.validacion_superficie or {}).get("dictamen_superficie") or {})
    lineas = [
        *_envolver(16, "Expediente del predio"),
        (11, ""),
        *_envolver(11, f"{PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        *_envolver(11, f"Persona: {fila.nombre_solicitante}. Tipo: {TIPOS_PERSONA.get(fila.tipo, fila.tipo)}."),
        *_envolver(11, f"Predio: {fila.nombre_predio or 'sin predio'}."),
        *_envolver(11, f"Municipio: {fila.municipio or 'sin municipio'}. Localidad: {fila.localidad or 'sin localidad'}."),
        *_envolver(11, f"Delegación: {fila.delegacion}."),
        (11, ""),
        *_envolver(12, "Visita técnica"),
    ]
    if resumen.get("declarada"):
        lineas.extend(_envolver(11, f"Superficie declarada: {resumen['declarada']} ha."))
    if resumen.get("geografica"):
        lineas.extend(_envolver(11, f"Superficie del polígono de la visita: {resumen['geografica']} ha."))
    elif fila.wkt:
        lineas.extend(_envolver(11, f"Superficie del polígono de la visita: {fila.superficie_ha} ha."))
    if resumen.get("comprobada"):
        lineas.extend(_envolver(11, f"Superficie comprobada: {resumen['comprobada']} ha."))
    if resumen.get("resultado"):
        lineas.extend(_envolver(11, RESULTADOS_SUPERFICIE.get(resumen["resultado"], resumen["resultado"])))
    if resumen.get("observaciones"):
        lineas.extend(_envolver(11, f"Observaciones de la visita: {resumen['observaciones']}."))
    if resumen.get("fecha_validacion"):
        lineas.extend(_envolver(11, f"Fecha de la validación: {_fecha_texto(resumen['fecha_validacion'])}."))
    if dictamen.get("superficie_factible"):
        lineas.extend(_envolver(11, f"Superficie factible del dictamen: {dictamen['superficie_factible']} ha."))
    if dictamen.get("justificacion"):
        lineas.extend(_envolver(11, f"Justificación del dictamen: {dictamen['justificacion']}."))
    if dictamen.get("fecha_dictamen"):
        lineas.extend(_envolver(11, f"Fecha del dictamen de superficie: {_fecha_texto(dictamen['fecha_dictamen'])}."))
    if informe.get("fecha_visita") or informe.get("tecnico"):
        lineas.extend(_envolver(11, f"Fecha de la visita: {_fecha_texto(informe.get('fecha_visita')) or 'sin fecha'}. Técnico: {informe.get('tecnico') or 'sin nombre'}."))
    terrenos = []
    for clave, titulo in TECNICOS.get(fila.programa, []):
        valor = (fila.datos_tecnicos or {}).get(clave)
        if valor in (None, "", "0", "0.0", 0, 0.0):
            continue
        texto = VALORES_VISITA.get(str(valor), str(valor))
        terrenos.append(f"{titulo}: {texto}")
    if terrenos:
        lineas.append((11, ""))
        lineas.extend(_envolver(12, "Terreno registrado"))
        for texto in terrenos:
            lineas.extend(_envolver(11, texto))
    if datos:
        lineas.append((11, ""))
        lineas.extend(_envolver(12, "Datos del terreno en la visita"))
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
                    frase = f"{terreno}, {zona}: {', '.join(medidas) or 'sin medidas'}" if zona else f"{terreno}: {', '.join(medidas) or 'sin medidas'}"
                    lineas.extend(_envolver(11, frase))
                continue
            texto = ", ".join(str(parte) for parte in valor) if isinstance(valor, list) else VALORES_VISITA.get(str(valor), str(valor))
            lineas.extend(_envolver(11, f"{TITULOS_VISITA.get(clave, clave)}: {texto}"))
    if informe.get("observaciones"):
        lineas.extend(_envolver(11, f"Observaciones del informe: {informe['observaciones']}."))
    if fila.reintegro is not None and fila.reintegro.superficie_acreditada is not None:
        lineas.extend(_envolver(11, f"Superficie acreditada en el cierre: {fila.reintegro.superficie_acreditada:g} ha."))
    puntos = _puntos_predio(fila)
    lineas.append((11, ""))
    lineas.extend(_envolver(12, "Polígono del shapefile"))
    if puntos:
        lineas.extend(_envolver(11, f"La hoja siguiente muestra el polígono sobre el mapa del llenado. El contorno claro es el municipio y el polígono verde es el predio. Tiene {len(puntos)} vértices, en WGS 84. El archivo de origen es predio.shp, con su .shx y su .dbf."))
        if len(puntos) <= 12:
            for indice, (lon, lat) in enumerate(puntos, start=1):
                lineas.extend(_envolver(11, f"Vértice {indice}: {lon:.6f}, {lat:.6f}."))
    else:
        lineas.extend(_envolver(11, "La visita no dejó polígono."))
    return lineas


def _dibujo_poligono(puntos: list[tuple[float, float]]) -> str:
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


def _pdf_predio(fila: Solicitud) -> bytes:
    paginas: list[bytes] = []
    actual = ["BT"]
    y = 740
    for tamano, texto in _predio(fila):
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
    puntos = _puntos_predio(fila)
    from app.mapa_predio import ALTO, ANCHO, jpeg_mapa
    jpeg = jpeg_mapa(puntos, fila.municipio or "") if puntos else None
    if puntos:
        if jpeg:
            hoja = (
                f"BT\n/F1 16 Tf\n1 0 0 1 56 740 Tm\n({_escapar('Polígono del shapefile de la visita')}) Tj\n"
                f"/F1 9 Tf\n1 0 0 1 56 118 Tm\n({_escapar('Mapa del llenado. El contorno claro es el municipio. © OpenStreetMap.')}) Tj\nET\n"
                "q\n500 0 0 333.33 56 150 cm\n/Im1 Do\nQ"
            )
        else:
            hoja = f"BT\n/F1 16 Tf\n1 0 0 1 56 740 Tm\n({_escapar('Polígono del shapefile de la visita')}) Tj\nET\n" + _dibujo_poligono(puntos)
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


def _administrativo(fila: Solicitud) -> list[tuple[int, str]]:
    resolucion = fila.resolucion.resultado if fila.resolucion is not None else "sin resolución"
    lineas = [
        _linea(16, "Expediente administrativo"),
        _linea(11, ""),
        _linea(11, f"{fila.nombre_solicitante}. {PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        _linea(11, f"Recepción: {fila.quien_recibio or 'sin registro'}. {fila.fecha_recepcion.isoformat() if fila.fecha_recepcion else 'sin fecha'}."),
        _linea(11, f"Dictamen jurídico: {fila.dictamen_juridico or 'sin dictamen'}. Dictamen técnico: {fila.dictamen_tecnico or 'sin dictamen'}."),
        _linea(11, f"Resolución: {resolucion}. Informe: {fila.informe_marca or 'sin marca'}."),
    ]
    if fila.reintegro is not None and fila.reintegro.acuerdo:
        lineas.append(_linea(11, f"Acuerdo {fila.reintegro.acuerdo}. Resultado del apoyo: {fila.cierre_tipo}."))
    else:
        lineas.append(_linea(11, f"Resultado del apoyo: {fila.cierre_tipo}."))
    return lineas


def _generar(fila: Solicitud, quien_id: int, db: Session) -> None:
    piezas = {"pagos": _pdf(_pagos(fila)), "predio": _pdf_predio(fila), "administrativo": _pdf(_administrativo(fila))}
    for clave, clase, titulo in CIERRE_ARCHIVOS:
        guardar_archivo(fila.id, piezas[clave], f"{clave}.pdf", clase, titulo, quien_id, db)


def _pieza(fila: Queja) -> dict:
    solicitud = fila.solicitud
    return {
        "id": fila.id,
        "solicitud_id": fila.solicitud_id,
        "nombre": solicitud.nombre_solicitante,
        "programa": solicitud.programa,
        "nombre_predio": solicitud.nombre_predio,
        "texto": fila.texto,
        "respuesta": fila.respuesta or "",
    }


def _pieza_archivo(fila: Solicitud, resultado: str) -> dict:
    cierre = _cierre(fila)
    notas = _notas(fila)
    for pieza in cierre["archivos"]:
        pieza["nota"] = notas.get(pieza["clave"], "")
    return {
        "id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "resultado": fila.cierre_tipo or resultado,
        "resumen": _resumen(fila, fila.cierre_tipo or resultado),
        "linea": _linea_caso(fila),
        "hechos": _hechos(fila),
        "fecha": _fecha_pase(fila),
        "pasado": bool(fila.cierre_tipo),
        "cierre": cierre,
    }


def _pasar(fila: Solicitud, tipo: str | None, db: Session, quien: dict) -> dict:
    if fila is None or not en_periodo(fila):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.cierre_tipo:
        raise HTTPException(status_code=409, detail="El expediente ya está en gestión documental")
    derivado = resultado_archivo(fila) if tipo is None else ""
    if tipo is None:
        tipo = derivado or "ninguno"
    if tipo not in TIPOS:
        raise HTTPException(status_code=422, detail="El resultado es cierre o reintegro")
    if not derivado:
        derivado = resultado_archivo(fila)
    if not derivado:
        raise HTTPException(status_code=422, detail="El apoyo todavía no está listo para gestión documental")
    if tipo != derivado:
        raise HTTPException(status_code=422, detail="El resultado sale de lo que ya quedó en el expediente")
    fila.cierre_tipo = derivado
    fila.estado = "cerrada"
    _generar(fila, quien["id"], db)
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    db.commit()
    return _pieza_archivo(fila, derivado)


@router.get("/seguimiento/archivo")
def bandeja_pase(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).unique().all()
    resultados = resultados_archivo(filas)
    return [_pieza_archivo(fila, resultados[fila.id]) for fila in filas if resultados[fila.id]]


@router.get("/seguimiento/archivo/{solicitud_id}")
def detalle_pase(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    resultado = fila.cierre_tipo or resultado_archivo(fila)
    if not resultado:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return _pieza_archivo(fila, resultado)


@router.post("/seguimiento/archivo/{solicitud_id}")
def pasar_archivo(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = fila_de(db, solicitud_id, bloquear=True)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return _pasar(fila, None, db, quien)


@router.post("/seguimiento/solicitudes/{solicitud_id}/cierre")
def registrar_cierre(solicitud_id: int, tipo: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = fila_de(db, solicitud_id, bloquear=True)
    pieza = _pasar(fila, tipo, db, quien)
    return {**serializar(fila_de(db, solicitud_id), quien), "nombre_solicitante": pieza["nombre_solicitante"], "cierre": pieza["cierre"]}


@router.get("/archivo/solicitudes")
def bandeja_archivo(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _acceso_archivo(quien)
    filas = db.scalars(
        select(Solicitud).options(*CARGA).where(Solicitud.cierre_tipo != "").order_by(Solicitud.id.desc())
    ).unique().all()
    return [_pieza_archivo(fila, fila.cierre_tipo) for fila in filas]


@router.get("/archivo/solicitudes/{solicitud_id}")
def detalle_archivo(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _acceso_archivo(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not fila.cierre_tipo:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return _pieza_archivo(fila, fila.cierre_tipo)


@router.get("/indicadores")
def indicadores(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"uippe"})
    filas = db.scalars(select(Solicitud).options(
        selectinload(Solicitud.resolucion), selectinload(Solicitud.pedidos), selectinload(Solicitud.visitas),
    )).all()
    return calcular_indicadores(filas)


@router.post("/quejas")
def presentar_queja(solicitud_id: int = Form(...), texto: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        raise HTTPException(status_code=422, detail="Si quien solicita no es beneficiario, la queja no se guarda")
    limpio = " ".join(texto.split())
    if not limpio:
        raise HTTPException(status_code=422, detail="La queja necesita un texto")
    if len(limpio) > 1000:
        raise HTTPException(status_code=422, detail="La queja admite 1000 caracteres")
    queja = Queja(solicitud_id=fila.id, cuenta_id=quien["id"], texto=limpio)
    db.add(queja)
    db.flush()
    db.refresh(queja)
    respuesta = _pieza(queja)
    db.commit()
    return respuesta


@router.get("/quejas")
def listar_quejas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    if quien["clase"] == "solicitante":
        consulta = select(Queja).options(selectinload(Queja.solicitud)).where(Queja.cuenta_id == quien["id"])
    elif quien["clase"] == "personal" and quien["puesto"] == "organo_control":
        consulta = select(Queja).options(selectinload(Queja.solicitud))
    else:
        raise HTTPException(status_code=403, detail="Este puesto no puede hacer esa operación")
    return [_pieza(fila) for fila in db.scalars(consulta.order_by(Queja.id.desc())).all()]


@router.post("/quejas/{queja_id}/respuesta")
def responder_queja(queja_id: int, respuesta: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"organo_control"})
    fila = db.scalar(select(Queja).options(selectinload(Queja.solicitud)).where(Queja.id == queja_id))
    if fila is None:
        raise HTTPException(status_code=404, detail="La queja no existe")
    if fila.respuesta:
        raise HTTPException(status_code=409, detail="La queja ya tiene respuesta")
    limpio = " ".join(respuesta.split())
    if not limpio:
        raise HTTPException(status_code=422, detail="La respuesta necesita un texto")
    if len(limpio) > 1000:
        raise HTTPException(status_code=422, detail="La respuesta admite 1000 caracteres")
    fila.respuesta = limpio
    fila.usuario_id = quien["id"]
    fila.respondido_en = datetime.utcnow()
    db.flush()
    cuerpo = _pieza(fila)
    db.commit()
    return cuerpo
