"""Errores de dominio. La capa API decide el estado HTTP que les corresponde."""


class NoEncontrado(Exception):
    """El recurso solicitado no existe o no es visible para quien pregunta."""


class Conflicto(Exception):
    """La transición solicitada no es válida en el estado actual."""


class ArchivoInvalido(ValueError):
    """El archivo no cumple el formato o el contenido admitido."""


class ArchivoDemasiadoGrande(ValueError):
    """El archivo supera el tope de almacenamiento."""
