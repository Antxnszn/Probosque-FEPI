"""Completa los apoyos ya aprobados que todavía no están en archivo.

Usa el monto de la lista publicada y las cifras que el expediente ya guardó.
No aprueba a quien sigue en trámite ni a quien quedó fuera.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.general.errores import DatoInvalido
from app.general.periodo import CLASE_CONTRATO
from app.general.superficie import hectareas
from app.infraestructura.clientes.formalizacion import planes_de_pago
from app.infraestructura.modelos import PedidoPago, Solicitud, VisitaSeguimiento
from app.infraestructura.persistencia.documentos import guardar_archivo
from app.infraestructura.persistencia.presupuesto import marcas_publicadas
from app.programas.periodo import paquete_listo, periodo_de

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
MEDICION = ("lluvia", "infiltracion", "pendiente", "cuenca_alta", "plantas_vistas", "obras_suelo", "especies")


def _motivo(exc: Exception) -> str:
    detalle = getattr(exc, "detail", None)
    if isinstance(detalle, str) and detalle:
        return detalle
    texto = str(exc).strip()
    return texto or "No se pudo pasar el apoyo"


def _pendientes(db: Session, convocatoria_id: int | None) -> list[int]:
    consulta = select(Solicitud).options(selectinload(Solicitud.resolucion)).where(Solicitud.cierre_tipo == "")
    if convocatoria_id is not None:
        consulta = consulta.where(Solicitud.convocatoria_id == convocatoria_id)
    filas = db.scalars(consulta).all()
    return [fila.id for fila in filas if fila.resolucion is not None and fila.resolucion.resultado == "aprobada"]


def resumen_ejercicios(db: Session) -> list[dict]:
    filas = db.scalars(select(Solicitud).options(selectinload(Solicitud.resolucion))).all()
    grupos: dict[int, dict] = {}
    for fila in filas:
        grupo = grupos.setdefault(
            fila.convocatoria_id,
            {
                "convocatoria_id": fila.convocatoria_id,
                "programa": fila.programa,
                "aprobadas": 0,
                "archivadas": 0,
                "en_tramite": 0,
            },
        )
        if fila.resolucion is None:
            grupo["en_tramite"] += 1
            continue
        if fila.resolucion.resultado == "aprobada":
            grupo["aprobadas"] += 1
            if fila.cierre_tipo:
                grupo["archivadas"] += 1
    return list(grupos.values())


def _archivo(fila: Solicitud, db: Session, quien: dict, clase: str, titulo: str, nombre: str) -> None:
    if any(documento.clase == clase for documento in fila.documentos):
        return
    documento = guardar_archivo(fila.id, PDF, nombre, clase, titulo, quien["id"], db)
    fila.documentos.append(documento)


def _medicion(fila: Solicitud) -> dict:
    visita = (fila.informe_visita or {}).get("datos") if isinstance(fila.informe_visita, dict) else {}
    fuentes = [visita if isinstance(visita, dict) else {}, fila.datos_tecnicos or {}]
    medicion: dict = {}
    for clave in MEDICION:
        for fuente in fuentes:
            valor = fuente.get(clave)
            if valor not in (None, "", []):
                medicion[clave] = valor
                break
    for fuente in fuentes:
        inventario = fuente.get("inventario")
        if isinstance(inventario, list) and inventario:
            medicion["inventario"] = inventario
            break
    return medicion


def _visita(fila: Solicitud, db: Session, quien: dict) -> None:
    if any(visita.cierre for visita in fila.visitas):
        return
    if any(visita.resultado == "incumplimiento" for visita in fila.visitas):
        return
    documento = guardar_archivo(
        fila.id, PDF, "minuta-verificacion.pdf", "minuta_verificacion", "Minuta de verificación", quien["id"], db,
    )
    fila.documentos.append(documento)
    superficie = hectareas(fila)
    visita = VisitaSeguimiento(
        solicitud_id=fila.id,
        fecha=date.today(),
        documento_id=documento.id,
        cierre=True,
        resultado="cumplio",
        superficie_acreditada=float(superficie) if superficie is not None else None,
        medicion=_medicion(fila) or None,
        usuario_id=quien["id"],
    )
    db.add(visita)
    fila.visitas.append(visita)
    if periodo_de(fila.programa).aviso and fila.aviso_termino is None:
        fila.aviso_termino = date.today()


def _pedido(fila: Solicitud, orden: int, porcentaje: int, monto, db: Session, quien: dict) -> None:
    actual = next((pedido for pedido in fila.pedidos if pedido.orden == orden), None)
    if actual is not None:
        if actual.estado != "avisado":
            actual.estado = "avisado"
            actual.fecha_aviso = date.today()
        return
    medio = "cheque" if periodo_de(fila.programa).fiduciaria else "transferencia"
    oficio = guardar_archivo(
        fila.id, PDF, f"oficio-{orden}.pdf", "oficio_pago", "Oficio de solicitud de pago", quien["id"], db,
    )
    fila.documentos.append(oficio)
    pedido = PedidoPago(
        solicitud_id=fila.id,
        orden=orden,
        porcentaje=porcentaje,
        monto=format(monto, "f"),
        medio=medio,
        estado="avisado",
        oficio_id=oficio.id,
        fecha_aviso=date.today(),
        usuario_id=quien["id"],
    )
    db.add(pedido)
    fila.pedidos.append(pedido)


def _pagos(fila: Solicitud, db: Session, quien: dict) -> None:
    if fila.reintegro is not None:
        return
    plan = planes_de_pago([fila], marcas_publicadas(db)).get(fila.id)
    if plan is None or plan.monto is None or plan.inicial is None or plan.porcentaje is None:
        raise DatoInvalido("Este apoyo no tiene monto de la lista publicada")
    _pedido(fila, 1, plan.porcentaje, plan.inicial, db, quien)
    if plan.requiere_segunda and plan.segunda is not None:
        _pedido(fila, 2, 100 - plan.porcentaje, plan.segunda, db, quien)


def preparar(fila: Solicitud, db: Session, quien: dict) -> None:
    _archivo(fila, db, quien, CLASE_CONTRATO, "Contrato de adhesión", "contrato.pdf")
    if fila.reintegro is not None:
        if fila.reintegro.deposito_en is None:
            fila.reintegro.deposito_en = date.today()
            fila.reintegro.deposito_usuario_id = quien["id"] or None
        db.flush()
        return
    politica = periodo_de(fila.programa)
    for _clave, clase, titulo in (*politica.informe, *politica.delegacion):
        _archivo(fila, db, quien, clase, titulo, f"{clase}.pdf")
    _visita(fila, db, quien)
    db.flush()
    db.expire(fila, ["documentos", "visitas"])
    if not paquete_listo(fila):
        raise DatoInvalido("El paquete de este programa no quedó completo")
    fila.informe_marca = "completo"
    _pagos(fila, db, quien)
    db.flush()


def llevar(db: Session, quien: dict, convocatoria_id: int | None = None) -> dict:
    from app.aplicacion.cierre import pasar
    from app.infraestructura.persistencia.solicitudes import fila_de

    folios: list[str] = []
    omitidas: list[dict] = []
    for solicitud_id in _pendientes(db, convocatoria_id):
        try:
            fila = fila_de(db, solicitud_id, bloquear=True)
            if fila is None or fila.cierre_tipo or fila.resolucion is None or fila.resolucion.resultado != "aprobada":
                db.rollback()
                continue
            if convocatoria_id is not None and fila.convocatoria_id != convocatoria_id:
                db.rollback()
                continue
            preparar(fila, db, quien)
            db.expire_all()
            pieza = pasar(fila_de(db, solicitud_id, bloquear=True), None, db, quien)
            folios.append(pieza["folio"] or str(solicitud_id))
        except Exception as exc:
            db.rollback()
            omitidas.append({"id": solicitud_id, "motivo": _motivo(exc)})
    return {"pasadas": len(folios), "folios": folios, "omitidas": omitidas}
