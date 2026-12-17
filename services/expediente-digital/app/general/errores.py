"""Errores de dominio. La capa API decide el estado HTTP que les corresponde."""


class DatoInvalido(ValueError):
    """Los datos no satisfacen el contrato de la operación."""


class Conflicto(Exception):
    """La transición solicitada no es válida en el estado actual."""


class SinPermiso(Exception):
    """La identidad no puede realizar la operación."""


class NoEncontrado(Exception):
    """El recurso no existe o no es visible para quien pregunta."""


class ArchivoDemasiadoGrande(ValueError):
    """El archivo supera el tope admitido."""


class RespuestaInvalida(Exception):
    """El servicio propietario devolvió una respuesta que no corresponde a la solicitud."""
