"""Líneas de texto de los dictámenes y minutas que genera el expediente."""

import textwrap
from datetime import datetime, timezone

from app.general.superficie_solicitud import resumen_superficie
from app.infraestructura.modelos import Solicitud
from app.infraestructura.documentos.acuse import PROGRAMAS, texto_fecha
from app.general.informe_visita import TITULOS as TITULOS_VISITA


def lineas_dictamen(fila: Solicitud, revisiones: list[dict], marca: str, emisor: str, criterio: str) -> list[tuple[int, str]]:
    programa = PROGRAMAS.get(fila.programa, fila.programa)
    conclusion = "Procedente" if marca == "procedente" else "No procedente"
    crudas: list[tuple[int, str]] = [
        (16, "PROBOSQUE"),
        (11, "Unidad Jurídica, de Igualdad de Género y Erradicación de la Violencia"),
        (14, "Dictamen jurídico"),
        (11, "Este documento evalúa la Solicitud Única, el registro de la persona y la documentación legal, y determina si la solicitud es procedente."),
        (11, ""),
        (12, "Solicitud"),
        (11, f"Folio: {fila.folio or 'Sin folio'}"),
        (11, f"Programa: {programa}"),
        (11, criterio),
        (11, f"Persona solicitante: {fila.nombre_solicitante or '-'}"),
        (11, ""),
        (12, "Documentos revisados"),
    ]
    if not revisiones:
        crudas.append((11, "Sin formatos ni documentación legal."))
    for item in revisiones:
        crudas.append((11, f"{item['titulo']}: {'Válido' if item['correcto'] else 'No válido'}"))
        if not item["correcto"] and item.get("nota"):
            crudas.append((11, f"Observaciones: {item['nota']}"))
    crudas.extend([
        (11, ""),
        (12, "Conclusión"),
        (11, conclusion),
        (11, f"Emite: {emisor or 'Unidad Jurídica'}"),
        (11, f"Fecha: {texto_fecha(datetime.now(timezone.utc))} (Ciudad de México)"),
    ])
    return [(tam, parte) for tam, texto in crudas for parte in (textwrap.wrap(texto, 90) or [""])]


def lineas_visita(fila: Solicitud, informe: dict, titulo: str, conclusion: str, emisor: str, oficina: str, proposito: str) -> list[tuple[int, str]]:
    resumen = resumen_superficie(fila)
    datos = informe.get("datos") or {}
    crudas: list[tuple[int, str]] = [
        (16, "PROBOSQUE"),
        (11, oficina),
        (14, titulo),
        (11, proposito),
        (11, ""),
        (12, "Solicitud"),
        (11, f"Folio: {fila.folio or 'Sin folio'}"),
        (11, f"Programa: {PROGRAMAS.get(fila.programa, fila.programa)}"),
        (11, f"Predio: {fila.nombre_predio or '-'}"),
        (11, f"Municipio: {fila.municipio or '-'}"),
        (11, f"Superficie propuesta: {(fila.validacion_superficie or {}).get('poligono_solicitante', {}).get('superficie_ha') or (fila.superficie_ha if fila.wkt else 'Sin polígono')} ha"),
        (11, f"Superficie del polígono de visita: {fila.superficie_ha if (fila.validacion_superficie or {}).get('poligono_solicitante') and fila.wkt else 'Sin polígono de visita'} ha"),
        (11, f"Superficie comprobada: {resumen.get('comprobada') or 'Sin comprobar'} ha"),
        (11, f"Fecha: {informe.get('fecha_visita') or 'Sin fecha'}"),
        (11, f"Técnico: {informe.get('tecnico') or '-'}"),
        (11, ""),
        (12, "Datos del terreno"),
    ]
    if not datos:
        crudas.append((11, "Sin datos del terreno."))
    nombres_terreno = {
        "maderable": "Plantación maderable", "navideno": "Plantación navideña", "reforestacion": "Reforestación",
        "templado": "Bosque templado", "tropical": "Bosque tropical caducifolio", "semiarida": "Vegetación semiárida",
        "preservacion_2023": "Preservación 2023", "preservacion_2024": "Preservación 2024", "preservacion_2025": "Preservación 2025",
        "mantenimiento_2023": "Mantenimiento 2023", "mantenimiento_2024": "Mantenimiento 2024", "mantenimiento_2025": "Mantenimiento 2025",
    }
    nombres_zona = {"templada": "zona templada", "semiarida": "zona semiárida", "tropical": "bosque tropical caducifolio", "calida": "zona cálida"}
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
                    nombre_cobertura = "cobertura arbolada" if tramo.get("concepto") in {"templado", "tropical", "semiarida"} else "cobertura de bosque natural"
                    medidas.append(f"{nombre_cobertura} {tramo['cobertura']} %")
                if tramo.get("sobrevivencia") not in (None, ""):
                    medidas.append(f"sobrevivencia {tramo['sobrevivencia']} %")
                terreno = nombres_terreno.get(tramo.get("concepto"), tramo.get("concepto"))
                zona = nombres_zona.get(tramo.get("zona") or "")
                crudas.append((11, f"{terreno}, {zona}: {', '.join(medidas) or 'sin medidas'}" if zona else f"{terreno}: {', '.join(medidas) or 'sin medidas'}"))
            continue
        if clave in {"dibujo_poligonos", "dibujo_activo"}:
            continue
        texto = ", ".join(str(parte) for parte in valor) if isinstance(valor, list) else str(valor)
        crudas.append((11, f"{TITULOS_VISITA.get(clave, clave)}: {texto}"))
    if informe.get("observaciones"):
        crudas.extend([(11, ""), (11, f"Observaciones: {informe['observaciones']}")])
    crudas.extend([
        (11, ""),
        (12, "Conclusión"),
        (11, conclusion),
        (11, f"Emite: {emisor or 'Delegación'}"),
        (11, f"Fecha de registro: {texto_fecha(datetime.now(timezone.utc))} (Ciudad de México)"),
    ])
    return [(tam, parte) for tam, texto in crudas for parte in (textwrap.wrap(texto, 90) or [""])]


