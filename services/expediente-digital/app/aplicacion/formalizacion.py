"""Casos de uso de formalización, seguimiento y adhesión.

Coordinan las políticas del programa, las decisiones de los servicios internos
y la persistencia del expediente. No conocen FastAPI: los rechazos se expresan
con errores de dominio y el adaptador HTTP los traduce.
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.general.acceso import puede_ver
from app.general.adhesion import documento, estado, instrumento, pendiente, piezas
from app.general.bancarios import clabe_de, datos_bancarios
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.general.periodo import CLASE_CONTRATO, beneficiaria_activa, en_periodo
from app.general.resumen import resumen_expediente
from app.general.superficie import hectareas
from app.infraestructura.clientes.dictaminacion import situaciones
from app.infraestructura.clientes.formalizacion import (
    Condiciones,
    condiciones_adhesion,
    fecha_publicacion,
    validar_compromisos,
)
from app.infraestructura.documentos.archivos import ArchivoSubido, leer_pdf
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import Compromiso, ContratoExpediente, DocumentoSolicitud, Solicitud
from app.infraestructura.persistencia.documentos import guardar_archivo
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.solicitudes import CARGA, fila_de, marcar
from app.programas.periodo import es_navidad, paquete_listo, periodo_de, pide_clabe, piezas_anexo


def _filas(db: Session) -> list[Solicitud]:
    return list(db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all())


def _bloqueada(db: Session, solicitud_id: int) -> Solicitud | None:
    return db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())


def _pieza_nueva(
    fila: Solicitud,
    clave: str,
    clase: str,
    archivo: ArchivoSubido | None,
    quien_id: int,
    db: Session,
    titulo: str = "",
) -> bool:
    pdf = leer_pdf(archivo)
    if pdf is None:
        return any(item.clase == clase for item in fila.documentos)
    for viejo in [item for item in list(fila.documentos) if item.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien_id, db)
    return True


def _pieza_informe(fila: Solicitud, clave: str) -> tuple[str, str, str]:
    pieza = next((item for item in periodo_de(fila.programa).informe if item[0] == clave), None)
    if pieza is None:
        raise DatoInvalido("Ese archivo no corresponde a este programa")
    return pieza


def _exigir_beneficiaria(fila: Solicitud | None) -> Solicitud:
    if fila is None or not beneficiaria_activa(fila):
        raise NoEncontrado("La solicitud no existe")
    return fila


# Lectura de la bandeja de pagos y de adhesión

def _hechos(fila: Solicitud, condicion: Condiciones) -> str:
    superficie = hectareas(fila)
    partes = [fila.nombre_predio or "Sin predio"]
    if superficie is not None:
        partes.append(f"{superficie:g} ha")
    partes.append("Beneficiaria")
    if fila.resolucion is not None:
        partes.append(f"Publicada el {fecha_publicacion(fila.resolucion.fecha_resolucion)}")
    partes.append(f"Firma en persona en la delegación de {fila.delegacion}")
    return " · ".join(partes) + "." + condicion.nota


def lectura_adhesion(fila: Solicitud, condicion: Condiciones) -> dict:
    lista = []
    for clave, clase, titulo in piezas(fila):
        actual = documento(fila, clase)
        if clase == CLASE_CONTRATO and instrumento(fila) == "convenio":
            titulo = "Convenio de concertación"
        lista.append(
            {
                "clave": clave,
                "titulo": titulo,
                "documento_id": actual.id if actual else None,
                "nombre": actual.nombre if actual else "",
            }
        )
    return {
        "id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "es_navidad": es_navidad(fila),
        "plazo": condicion.plazo,
        "hechos": _hechos(fila, condicion),
        "adhesion": estado(fila),
        "instrumento": instrumento(fila),
        "pide_clabe": pide_clabe(fila),
        "banco": (fila.datos_bancarios or {}).get("banco", ""),
        "cuenta": (fila.datos_bancarios or {}).get("cuenta", ""),
        "clabe": (fila.datos_bancarios or {}).get("clabe", ""),
        "piezas": lista,
    }


def lecturas_adhesion(filas: list[Solicitud]) -> list[dict]:
    condiciones = condiciones_adhesion(filas)
    return [lectura_adhesion(fila, condiciones[fila.id]) for fila in filas]


def datos_pago(db: Session) -> list[dict]:
    visibles = [
        fila
        for fila in _filas(db)
        if documento(fila, CLASE_CONTRATO) is not None
        and fila.resolucion is not None
        and fila.resolucion.resultado == "aprobada"
    ]
    return lecturas_adhesion(visibles)


def bandeja_finanzas(db: Session, quien: dict) -> list[Solicitud]:
    return [fila for fila in _filas(db) if puede_ver(fila, quien)]


def detalle_finanzas(db: Session, solicitud_id: int, quien: dict) -> Solicitud:
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    return fila


# Formalización del contrato

def guardar_contrato(
    db: Session,
    solicitud_id: int,
    *,
    formalizado: str,
    compromisos: list[str],
    clabe: str,
    archivo: ArchivoSubido | None,
    metas: ArchivoSubido | None,
    cuenta: ArchivoSubido | None,
    anexo: ArchivoSubido | None,
    quien: dict,
) -> Solicitud:
    if formalizado not in {"si", "no"}:
        raise DatoInvalido("Indica si el contrato quedó formalizado")
    fila = _bloqueada(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien) or not (
        fila.resolucion is not None and fila.resolucion.resultado == "aprobada"
    ):
        raise NoEncontrado("La solicitud no existe")
    if fila.contrato is not None and fila.contrato.formalizado:
        raise Conflicto("El contrato ya quedó formalizado")
    textos = validar_compromisos(compromisos)
    pdf = leer_pdf(archivo)
    if pdf is None and (fila.contrato is None or fila.contrato.documento_id is None):
        raise DatoInvalido("La evidencia debe ser un PDF válido")
    digitos = clabe_de(fila, clabe, formalizado)
    cargas = {"metas": metas, "cuenta": cuenta, "anexo": anexo}
    if formalizado == "si":
        for clave, clase, titulo in piezas_anexo(fila):
            llega = cargas.get(clave)
            ya = any(item.clase == clase for item in fila.documentos)
            if not ya and (llega is None or not (llega.filename or "").strip()):
                raise DatoInvalido(f"Falta {titulo}")
    try:
        contrato = fila.contrato
        if pdf is not None:
            nuevo = guardar_archivo(solicitud_id, pdf[0], pdf[1], "contrato", "Contrato firmado", quien["id"], db)
            if contrato is None:
                contrato = ContratoExpediente(
                    solicitud_id=solicitud_id, documento_id=nuevo.id, formalizado=False, usuario_id=quien["id"]
                )
                db.add(contrato)
                db.flush()
            else:
                contrato.documento_id = nuevo.id
        if contrato is None:
            raise DatoInvalido("La evidencia debe ser un PDF válido")
        for viejo in list(contrato.compromisos):
            db.delete(viejo)
        db.flush()
        contrato.compromisos = [
            Compromiso(contrato_id=contrato.id, orden=orden, texto=texto, marcado=False)
            for orden, texto in enumerate(textos)
        ]
        db.flush()
        db.expire(contrato, ["compromisos"])
        contrato.formalizado = formalizado == "si"
        contrato.clabe = digitos
        contrato.usuario_id = quien["id"]
        for clave, clase, _titulo in piezas(fila):
            _pieza_nueva(fila, clave, clase, cargas.get(clave), quien["id"], db)
        if contrato.formalizado:
            fila.estado = "formalizada"
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos", "contrato"])
        fila = fila_de(db, solicitud_id)
        uniformar_nombres(fila)
        db.commit()
        return fila
    except IntegrityError as exc:
        db.rollback()
        raise Conflicto("El contrato ya quedó registrado") from exc
    except Exception:
        db.rollback()
        raise


# Seguimiento

def resumen_periodo(fila: Solicitud) -> dict:
    periodo = resumen_expediente(fila)
    return {
        "id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "visitas": len(periodo["visitas"]),
        "marca": periodo["marca"],
        "paquete": periodo["paquete"],
        "reintegro": bool(periodo.get("reintegro")),
        "navidad": periodo["navidad"],
        "estado": periodo["marca"] or ("listo" if periodo["paquete"] else "abierto"),
    }


def bandeja_seguimiento(db: Session) -> list[dict]:
    return [resumen_periodo(fila) for fila in _filas(db) if en_periodo(fila)]


def detalle_seguimiento(db: Session, solicitud_id: int, quien: dict) -> Solicitud:
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila) or fila.estado in {"cerrada", "archivada"}:
        raise NoEncontrado("La solicitud no existe")
    return fila


def marcar_compromiso(
    db: Session,
    compromiso_id: int,
    marcado: str,
    archivo: ArchivoSubido | None,
    quien: dict,
) -> Solicitud:
    if marcado not in {"si", "no"}:
        raise DatoInvalido("Indica si el compromiso lleva marca de avance")
    compromiso = db.scalar(select(Compromiso).where(Compromiso.id == compromiso_id))
    if compromiso is None:
        raise NoEncontrado("El compromiso no existe")
    fila = fila_de(db, compromiso.contrato.solicitud_id)
    if fila is None or not puede_ver(fila, quien) or fila.contrato is None or not fila.contrato.formalizado:
        raise NoEncontrado("El compromiso no existe")
    if archivo is not None and (archivo.filename or "").strip():
        raise DatoInvalido("El compromiso no lleva archivo")
    compromiso.marcado = marcado == "si"
    compromiso.marcado_por = quien["id"]
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "contrato"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    db.commit()
    return fila


def guardar_informe(db: Session, solicitud_id: int, clave: str, archivo: ArchivoSubido | None, quien: dict) -> Solicitud:
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise NoEncontrado("La solicitud no existe")
    if not en_periodo(fila) or fila.estado in {"cerrada", "archivada"}:
        raise DatoInvalido("El expediente todavía no está en seguimiento")
    _, clase, titulo = _pieza_informe(fila, clave)
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise DatoInvalido("La evidencia debe ser un PDF válido")
    for viejo in [item for item in list(fila.documentos) if item.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien["id"], db)
    fila.informe_marca = ""
    fila.informe_correccion = ""
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    db.commit()
    return fila


def marcar_informe(db: Session, solicitud_id: int, marca: str, correccion: str, quien: dict) -> Solicitud:
    if marca not in {"completo", "pendiente"}:
        raise DatoInvalido("La marca del paquete es completo o pendiente")
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila):
        raise NoEncontrado("La solicitud no existe")
    if marca == "completo" and not paquete_listo(fila):
        if any(visita.resultado == "incumplimiento" for visita in fila.visitas):
            raise DatoInvalido(
                "El hallazgo de la delegación está en reintegro. Este programa no se marca completo."
            )
        raise DatoInvalido("Falta el cierre de este programa")
    fila.informe_marca = marca
    fila.informe_correccion = ""
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    db.commit()
    return fila


# Adhesión de Área Técnica

def _fuera(filas: list[Solicitud]) -> dict:
    publicadas = {fila.convocatoria_id for fila in filas if fila.resolucion is not None}
    pendientes = situaciones(f for f in filas if f.convocatoria_id in publicadas and f.resolucion is None)
    espera = no_factibles = sin_dictamen = 0
    for fila in filas:
        if fila.convocatoria_id not in publicadas:
            continue
        if fila.resolucion is not None and fila.resolucion.resultado == "lista_espera":
            espera += 1
        elif fila.resolucion is not None and fila.resolucion.resultado == "no_aprobada":
            no_factibles += 1
        elif (
            fila.resolucion is None
            and fila.estado in {"enviada", "subsanacion", "recibida", "dictaminada_juridico", "dictaminada_tecnico"}
            and not pendientes[fila.id].listos
        ):
            sin_dictamen += 1
    return {"espera": espera, "no_factibles": no_factibles, "sin_dictamen": sin_dictamen}


def bandeja_adhesion(db: Session) -> dict:
    filas = _filas(db)
    return {"filas": lecturas_adhesion([fila for fila in filas if pendiente(fila)]), "fuera": _fuera(filas)}


def detalle_adhesion(db: Session, solicitud_id: int) -> dict:
    return lecturas_adhesion([_exigir_beneficiaria(fila_de(db, solicitud_id))])[0]


def guardar_adhesion(
    db: Session,
    solicitud_id: int,
    *,
    instrumento_texto: str,
    archivo: ArchivoSubido | None,
    metas: ArchivoSubido | None,
    asesor: ArchivoSubido | None,
    proyecto: ArchivoSubido | None,
    documento_bancario: ArchivoSubido | None,
    banco: str,
    cuenta: str,
    clabe: str,
    quien: dict,
) -> dict:
    fila = _exigir_beneficiaria(_bloqueada(db, solicitud_id))
    if fila.estado != "resuelta" or (fila.contrato is not None and fila.contrato.formalizado):
        raise Conflicto("El contrato ya quedó formalizado")
    if documento(fila, CLASE_CONTRATO) is not None:
        raise Conflicto("El contrato ya está en el expediente")
    condicion = condiciones_adhesion([fila], instrumento_texto)[fila.id]
    titulo_contrato = condicion.titulo
    cargas = {
        "archivo": archivo,
        "metas": metas,
        "asesor": asesor,
        "proyecto": proyecto,
        "documento_bancario": documento_bancario,
    }
    for clave, clase, titulo in piezas(fila):
        llega = cargas.get(clave)
        if not any(item.clase == clase for item in fila.documentos) and (
            llega is None or not (llega.filename or "").strip()
        ):
            raise DatoInvalido(f"Falta {titulo}")
    bancarios = datos_bancarios(fila, banco, cuenta, clabe)
    try:
        for clave, clase, titulo in piezas(fila):
            _pieza_nueva(
                fila,
                clave,
                clase,
                cargas.get(clave),
                quien["id"],
                db,
                titulo_contrato if clase == CLASE_CONTRATO else titulo,
            )
        actual = db.scalar(
            select(DocumentoSolicitud).where(
                DocumentoSolicitud.solicitud_id == fila.id, DocumentoSolicitud.clase == CLASE_CONTRATO
            )
        )
        if actual is not None:
            actual.titulo = titulo_contrato
        if bancarios is not None:
            bancario = db.scalar(
                select(DocumentoSolicitud).where(
                    DocumentoSolicitud.solicitud_id == fila.id,
                    DocumentoSolicitud.clase == "documento_bancario",
                )
            )
            fila.datos_bancarios = {**bancarios, "documento_id": bancario.id if bancario is not None else None}
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos"])
        fila = fila_de(db, solicitud_id)
        respuesta = lectura_adhesion(fila, condicion)
        db.commit()
        return respuesta
    except Exception:
        db.rollback()
        raise
