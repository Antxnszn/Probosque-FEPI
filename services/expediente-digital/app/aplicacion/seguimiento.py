"""Casos de uso de la visita de seguimiento de la delegación."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.aplicacion.reintegro import aplicar_resultado
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.general.informe_visita import medicion_visita
from app.general.periodo import CLASE_MINUTA, en_periodo
from app.infraestructura.documentos.archivos import ArchivoSubido, leer_pdf
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import Solicitud, VisitaSeguimiento
from app.infraestructura.persistencia.documentos import guardar_archivo
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.solicitudes import CARGA, fila_de, marcar
from app.programas.periodo import paquete_listo, periodo_de


def abierta(fila: Solicitud | None, quien: dict) -> Solicitud:
    if fila is None or not en_periodo(fila) or fila.delegacion != quien.get("delegacion"):
        raise NoEncontrado("La solicitud no existe")
    if fila.estado in {"cerrada", "archivada"}:
        raise Conflicto("El apoyo ya está cerrado")
    return fila


def fecha(texto: str) -> date:
    try:
        valor = date.fromisoformat(texto)
    except ValueError:
        raise DatoInvalido("La fecha no es válida") from None
    if valor > date.today():
        raise DatoInvalido("La fecha no puede ser posterior a hoy")
    return valor


def soltar(fila: Solicitud) -> None:
    if fila.informe_marca == "completo" and not paquete_listo(fila):
        fila.informe_marca = ""
        fila.informe_correccion = ""


def preparar(fila: Solicitud, quien: dict, db: Session) -> Solicitud:
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "visitas"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    return fila


def bandeja(db: Session, quien: dict) -> list[Solicitud]:
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return [fila for fila in filas if en_periodo(fila) and fila.delegacion == quien["delegacion"]]


def detalle(db: Session, solicitud_id: int, quien: dict) -> Solicitud:
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila) or fila.delegacion != quien["delegacion"]:
        raise NoEncontrado("La solicitud no existe")
    return fila


def guardar_visita(
    db: Session,
    solicitud_id: int,
    fecha_texto: str,
    archivo: ArchivoSubido | None,
    medicion: str,
    quien: dict,
) -> Solicitud:
    fila = abierta(fila_de(db, solicitud_id), quien)
    dia = fecha(fecha_texto)
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise DatoInvalido("La minuta debe ser un PDF válido")
    datos = medicion_visita(fila, medicion)
    documento = guardar_archivo(fila.id, pdf[0], pdf[1], CLASE_MINUTA, "Minuta de visita", quien["id"], db)
    db.add(
        VisitaSeguimiento(
            solicitud_id=fila.id,
            fecha=dia,
            documento_id=documento.id,
            cierre=False,
            usuario_id=quien["id"],
            medicion=datos,
        )
    )
    respuesta = preparar(fila, quien, db)
    db.commit()
    return respuesta


def marcar_visita(
    db: Session,
    solicitud_id: int,
    visita_id: int,
    cierre: str,
    resultado: str,
    causa: str,
    superficie: str,
    quien: dict,
) -> Solicitud:
    fila = abierta(fila_de(db, solicitud_id, bloquear=True), quien)
    if not periodo_de(fila.programa).marca_visita:
        raise DatoInvalido("En este programa la minuta no cierra el pago")
    visita = next((item for item in fila.visitas if item.id == visita_id), None)
    if visita is None:
        raise NoEncontrado("La visita no existe")
    if resultado:
        aplicar_resultado(fila, visita, resultado, causa, superficie, db, quien)
    else:
        if cierre not in {"si", "no"}:
            raise DatoInvalido("La marca de la minuta es si o no")
        if cierre == "si":
            for otra in fila.visitas:
                otra.cierre = otra.id == visita.id
        else:
            visita.cierre = False
    soltar(fila)
    respuesta = preparar(fila, quien, db)
    db.commit()
    return respuesta


def guardar_formato(
    db: Session,
    solicitud_id: int,
    clave: str,
    archivo: ArchivoSubido | None,
    quien: dict,
) -> Solicitud:
    fila = abierta(fila_de(db, solicitud_id), quien)
    pieza = next((item for item in periodo_de(fila.programa).delegacion if item[0] == clave), None)
    if pieza is None:
        raise DatoInvalido("Ese archivo no corresponde a este programa")
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise DatoInvalido("El documento debe ser un PDF válido")
    _, clase, titulo = pieza
    for viejo in [item for item in list(fila.documentos) if item.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien["id"], db)
    fila.informe_marca = ""
    fila.informe_correccion = ""
    respuesta = preparar(fila, quien, db)
    db.commit()
    return respuesta


def guardar_aviso(db: Session, solicitud_id: int, fecha_texto: str, quien: dict) -> Solicitud:
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"] or not en_periodo(fila) or fila.estado in {"cerrada", "archivada"}:
        raise NoEncontrado("La solicitud no existe")
    if not periodo_de(fila.programa).aviso:
        raise DatoInvalido("En este programa el informe final es el aviso de término")
    fila.aviso_termino = fecha(fecha_texto)
    respuesta = preparar(fila, quien, db)
    db.commit()
    return respuesta
