class DatoInvalido(ValueError):
    """Los datos no satisfacen el contrato de la operación."""


class Conflicto(Exception):
    """La transición solicitada no es válida en el estado actual."""
