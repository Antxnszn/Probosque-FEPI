"""Selección de evidencias, modalidad y área autorizada en cada operación documental."""

from app.general.periodo import CLASE_MINUTA, NUCLEO_ARCHIVOS, Periodo, es_incumplimiento
from app.programas import seleccionar
from app.programas.cc.periodo import PERIODO as CC
from app.programas.mfs.periodo import PERIODO as MFS
from app.programas.ps.periodo import PERIODO as PS
from app.programas.psa.periodo import PERIODO as PSA
from app.programas.rhf.periodo import PERIODO as RHF

PERIODO = {"CC": CC, "PSA": PSA, "RHF": RHF, "PS": PS, "MFS": MFS}


def periodo_de(programa: str) -> Periodo:
    return seleccionar(PERIODO, programa)


CLASES_INFORME = {clase for p in PERIODO.values() for _, clase, _ in p.informe}
CLASES_PERIODO = {
    *CLASES_INFORME, CLASE_MINUTA, "informe_final", "bitacora_auditoria",
    "verificacion_510", "acta_511", "minuta_verificacion",
    *(clase for p in PERIODO.values() for _, clase, _ in p.delegacion),
}
CLASES_ANEXO = {clase for _, clase, _ in NUCLEO_ARCHIVOS} | {p.metas[1] for p in PERIODO.values() if p.metas}


def es_navidad(fila) -> bool:
    return periodo_de(fila.programa).navidad(fila)


def pide_clabe(fila) -> bool:
    politica = periodo_de(fila.programa)
    return not politica.fiduciaria and not politica.navidad(fila)


def autorizado_pago(fila, puesto: str | None) -> bool:
    politica = periodo_de(fila.programa)
    return puesto == politica.puesto_pago and not politica.navidad(fila)


def piezas_anexo(fila) -> tuple[tuple[str, str, str], ...]:
    metas = periodo_de(fila.programa).metas
    piezas = (metas,) if metas else ()
    return piezas + NUCLEO_ARCHIVOS if fila.tipo == "nucleo_agrario" else piezas


def paquete_listo(fila) -> bool:
    politica = periodo_de(fila.programa)
    if es_incumplimiento(fila):
        return False
    clases = {doc.clase for doc in fila.documentos}
    return politica.completo(clases, any(visita.cierre for visita in fila.visitas))
