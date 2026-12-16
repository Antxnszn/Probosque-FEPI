"""Evidencias del expediente al formalizar, comprobar y cerrar un apoyo."""

from collections.abc import Callable
from dataclasses import dataclass

Pieza = tuple[str, str, str]

CLASE_CONTRATO = "contrato_adhesion"
BANCOS = {
    "Afirme", "Banca Mifel", "Banco Azteca", "Banco del Bajío", "Banco del Bienestar", "BanCoppel",
    "Banorte", "Banregio", "BBVA México", "Citibanamex", "Compartamos", "HSBC", "Inbursa", "Nu México",
    "Santander", "Scotiabank",
}
CIERRE_ARCHIVOS = (
    ("pagos", "expediente_pagos", "Expediente de pagos"),
    ("predio", "expediente_predio", "Expediente del predio"),
    ("administrativo", "expediente_administrativo", "Expediente administrativo"),
)
CLASES_CIERRE = {clase for _, clase, _ in CIERRE_ARCHIVOS}
NUCLEO_ARCHIVOS = (
    ("cuenta", "cuenta_mancomunada", "Cuenta mancomunada"),
    ("anexo", "anexo_tecnico", "Anexo técnico"),
)

CLASE_MINUTA = "minuta_seguimiento"


@dataclass(frozen=True)
class Periodo:
    completo: Callable[[set[str], bool], bool]
    informe: tuple[Pieza, ...] = ()
    delegacion: tuple[Pieza, ...] = ()
    metas: Pieza | None = None
    adhesion: Pieza | None = None
    aviso: bool = False
    marca_visita: bool = False
    fiduciaria: bool = False
    ajuste_proyecto: bool = False
    planta: bool = False
    solo_navidad: Callable[[dict], bool] | None = None

    @property
    def puesto_pago(self) -> str:
        return "fiduciaria" if self.fiduciaria else "administracion_finanzas"

    def navidad(self, fila) -> bool:
        return self.solo_navidad is not None and self.solo_navidad(fila.datos_tecnicos or {})


def en_periodo(fila) -> bool:
    if fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        return False
    if fila.estado not in {"resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}:
        return False
    if fila.contrato is not None and fila.contrato.documento_id:
        return True
    return any(documento.clase in {CLASE_CONTRATO, "contrato"} for documento in fila.documentos)


def beneficiaria_activa(fila) -> bool:
    return fila.estado in {"resuelta", "formalizada"} and fila.resolucion is not None and fila.resolucion.resultado == "aprobada"


def contrato_en_expediente(fila) -> bool:
    if fila.contrato is not None and fila.contrato.formalizado:
        return True
    return beneficiaria_activa(fila) and any(doc.clase == CLASE_CONTRATO for doc in fila.documentos)


def es_incumplimiento(fila) -> bool:
    return any(visita.resultado == "incumplimiento" for visita in fila.visitas)
