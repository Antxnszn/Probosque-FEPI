"""Transiciones y elegibilidad de una convocatoria individual."""

from datetime import date

from app.programas import ConvocatoriaInvalida, programa_de


def validar_fechas(inicio: date, fin: date) -> None:
    if fin < inicio:
        raise ConvocatoriaInvalida("El fin de la recepción es anterior al inicio")


def validar_tipo(tipo: str, programas: list[str], publicar: bool) -> None:
    if tipo != "individual":
        raise ConvocatoriaInvalida("La convocatoria es de un solo programa")
    if len(programas) > 1:
        raise ConvocatoriaInvalida("La convocatoria lleva un solo programa")
    if publicar and len(programas) != 1:
        raise ConvocatoriaInvalida("Elige un programa antes de publicar")


def validar_programas(claves: list[str]) -> list[str]:
    return list(dict.fromkeys(programa_de(clave).clave for clave in claves))


def validar_programa_individual(claves: list[str]) -> list[str]:
    """La convocatoria pertenece a un programa desde su creación, no solo al publicar."""
    if len(claves) != 1:
        raise ConvocatoriaInvalida("Elige un programa para la convocatoria")
    return validar_programas(claves)


def validar_publicacion(
    titulo: str, inicio: date, fin: date, programas: list[str], tiene_pdf: bool, texto: str,
) -> None:
    if not titulo.strip():
        raise ConvocatoriaInvalida("Falta el título de la convocatoria")
    validar_fechas(inicio, fin)
    validar_tipo("individual", programas, publicar=True)
    validar_programas(programas)
    if not tiene_pdf:
        raise ConvocatoriaInvalida("Falta el PDF de la convocatoria")
    if not texto.strip():
        raise ConvocatoriaInvalida("Falta el texto de la convocatoria")


def validar_anexo(nombre: str, tipo: str, programa: str, asignados: set[str]) -> tuple[str, str]:
    limpio = nombre.strip()
    if not limpio:
        raise ConvocatoriaInvalida("El anexo necesita un nombre")
    if tipo != "material":
        raise ConvocatoriaInvalida("En la convocatoria el anexo es material")
    clave = programa.strip()
    if clave not in asignados:
        raise ConvocatoriaInvalida("El anexo tiene que ser de un programa de esta convocatoria")
    return limpio, programa_de(clave).clave


def lectura(estado: str, inicio: date, fin: date, dia: date) -> str:
    """El ejercicio se consulta con el día operativo indicado por la plataforma."""
    if estado == "borrador":
        return "Borrador"
    if estado == "historica":
        return "Ejercicio cerrado"
    if dia < inicio:
        return "Recepción próxima"
    if dia > fin:
        return "Recepción cerrada"
    return "Recepción abierta"
