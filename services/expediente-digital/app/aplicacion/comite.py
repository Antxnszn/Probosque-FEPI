"""Casos de uso del Comité: sesión, publicación de listas y resolución.

La generación de los PDF de acta y de listas forma parte del artefacto que
produce el caso de uso. El adaptador HTTP solo devuelve la respuesta.
"""

import base64
import json
import re
from datetime import date
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.contratos.comite import AcuseEntrada, PublicarListasEntrada, RenglonLista
from app.general.acceso import puede_ver
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.infraestructura.clientes import dictaminacion
from app.infraestructura.clientes.dictaminacion import numero_lista
from app.infraestructura.documentos.acuse import PROGRAMAS as NOMBRES_PROGRAMA
from app.infraestructura.documentos.acuse import pdf_de_lineas
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import DocumentoSolicitud, PublicacionOperacion, ResolucionComite, Solicitud
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.presupuesto import anotar_lista_publicada
from app.infraestructura.persistencia.solicitudes import marcar
from app.infraestructura.persistencia.solicitudes import carga

LISTAS = (
    ("aprobada", "Aprobada con asignación de recursos"),
    ("lista_espera", "Aprobada sin asignación de recursos. Lista de espera"),
    ("no_aprobada", "No aprobada"),
)
TITULOS_PUBLICACION = {
    "primera": "Primera publicación",
    "asignacion_posterior": "Asignación posterior",
    "reasignacion": "Reasignación",
    "correccion": "Corrección",
}


def _texto_corto(texto: str, tope: int = 90) -> str:
    limpio = " ".join((texto or "").split())
    return (limpio[:tope] + "...") if len(limpio) > tope else limpio


def pdf_acuse(cuerpo: AcuseEntrada) -> bytes:
    return pdf_acuse_confirmado(cuerpo, dictaminacion.asistencia(cuerpo))


def pdf_acuse_confirmado(cuerpo: AcuseEntrada, evaluacion) -> bytes:
    from app.contratos.dictaminacion import Asistencia

    comite = evaluacion if isinstance(evaluacion, Asistencia) else Asistencia.model_validate(evaluacion)
    programa = (cuerpo.programa or "").strip().upper()
    nombre = NOMBRES_PROGRAMA.get(programa, programa)
    lineas: list[tuple[int, str]] = [
        (18, "PROBOSQUE"),
        (14, "Acuse de la sesión"),
        (12, "Asistencia y votación del comité"),
        (12, ""),
        (12, f"Programa: {nombre}"),
        (12, f"Sesión: {_texto_corto(cuerpo.sesion.strip(), 80)}"),
        (12, f"Acuerdo: {_texto_corto(cuerpo.acuerdo.strip(), 80)}"),
        (12, f"Fecha del acta: {comite.fecha}"),
        (12, ""),
    ]
    if comite.reglamento:
        lineas.append((12, "El quórum del reglamento interno quedó registrado."))
        lineas.append((11, "Las reglas no publican los asientos de este comité."))
        return pdf_de_lineas(lineas)
    presentes, minimo = comite.presentes, comite.minimo
    aprueban, en_contra, abstenciones = comite.aprueban, comite.en_contra, comite.abstenciones
    lineas.extend(
        [
            (12, f"Presentes con voto: {presentes} de {len(comite.votos)}. La mitad más uno es {minimo}."),
            (12, f"Aprueban {aprueban}. No aprueban {en_contra}. Abstenciones {abstenciones}."),
            (12, ""),
            (13, "Voto"),
        ]
    )
    for asiento in comite.votos:
        titulo, presencia = asiento.titulo, asiento.presencia
        if presencia == "estuvo":
            texto = f"{titulo}: Estuvo. {asiento.voto}."
        elif presencia == "no_estuvo":
            texto = f"{titulo}: No estuvo."
        else:
            texto = f"{titulo}: Sin registro."
        lineas.append((11, _texto_corto(texto, 90)))
    lineas.append((12, ""))
    lineas.append((13, "Voz, sin voto"))
    for asiento in comite.voz:
        titulo, presencia = asiento.titulo, asiento.presencia
        estado = "Estuvo" if presencia == "estuvo" else "No estuvo" if presencia == "no_estuvo" else "Sin registro"
        lineas.append((11, _texto_corto(f"{titulo}: {estado}.", 90)))
    return pdf_de_lineas(lineas)


def bandeja(db: Session, quien: dict) -> list[tuple[Solicitud, ResolucionComite | None, list[str]]]:
    filas = db.scalars(select(Solicitud).order_by(Solicitud.id.desc())).all()
    resoluciones = {
        r.solicitud_id: r
        for r in db.scalars(select(ResolucionComite).where(ResolucionComite.vigente.is_(True))).all()
    }
    visibles = [fila for fila in filas if puede_ver(fila, quien)]
    opciones = dictaminacion.situaciones(visibles)
    return [
        (fila, resoluciones.get(fila.id), opciones[fila.id].permitidos)
        for fila in visibles
        if opciones[fila.id].listos
    ]


def detalle(db: Session, solicitud_id: int, quien: dict) -> tuple[Solicitud, ResolucionComite | None, list[str]]:
    from app.infraestructura.clientes.dictaminacion import resultados_permitidos

    fila = carga(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    resolucion = db.scalar(
        select(ResolucionComite).where(
            ResolucionComite.solicitud_id == solicitud_id, ResolucionComite.vigente.is_(True)
        )
    )
    return fila, resolucion, sorted(resultados_permitidos(fila.dictamen_juridico, fila.dictamen_tecnico))


def lista_para_pdf(db: Session, convocatoria_id: int, quien: dict) -> tuple[list[Solicitud], dict[int, ResolucionComite]]:
    filas = [
        fila
        for fila in db.scalars(select(Solicitud).where(Solicitud.convocatoria_id == convocatoria_id)).all()
        if puede_ver(fila, quien)
    ]
    if not filas:
        raise NoEncontrado("Esta convocatoria no tiene solicitudes en el comité")
    resoluciones = {
        item.solicitud_id: item
        for item in db.scalars(
            select(ResolucionComite).where(
                ResolucionComite.solicitud_id.in_([fila.id for fila in filas]),
                ResolucionComite.vigente.is_(True),
            )
        ).all()
    }
    return filas, resoluciones


def pdf_lista(convocatoria_id: int, filas: list[Solicitud], resoluciones: dict[int, ResolucionComite]) -> bytes:
    resueltas = [fila for fila in filas if fila.id in resoluciones]
    programa = NOMBRES_PROGRAMA.get(filas[0].programa, filas[0].programa)
    lineas: list[tuple[int, str]] = [
        (18, "PROBOSQUE"),
        (14, "Resultados del comité"),
        (12, f"Convocatoria {convocatoria_id}. Programa: {programa}"),
        (12, ""),
    ]
    for clave, titulo in LISTAS:
        lineas.append((13, titulo))
        grupo = [fila for fila in resueltas if resoluciones[fila.id].resultado == clave]
        if clave == "aprobada" and grupo:
            lineas.append((11, "La firma del contrato es en persona, en los diez días"))
            lineas.append((11, "hábiles siguientes a la publicación de esta lista."))
        lineas.append((11, "Sin solicitudes.") if not grupo else (11, ""))
        for fila in grupo:
            texto = " ".join(
                f"{fila.folio or 'Sin folio'}  {fila.nombre_solicitante}  {fila.nombre_predio or 'Sin predio'}  {fila.municipio}".split()
            )
            lineas.append((11, texto[:90]))
        lineas.append((12, ""))
    return pdf_de_lineas(lineas)


def _renglon_publico(fila: Solicitud, renglon: RenglonLista) -> dict:
    return {
        "folio": fila.folio or "Sin folio",
        "municipio": fila.municipio or "",
        "delegacion": fila.delegacion or "Sin delegación",
        "modalidad": _texto_corto(renglon.modalidad or "N/A", 120),
        "superficie": numero_lista(renglon.superficie),
        "monto": numero_lista(renglon.monto),
        "motivo": _texto_corto(renglon.motivo, 500),
        "lugar": renglon.lugar,
    }


def _pdf_publicacion(
    convocatoria_id: int,
    programa: str,
    beneficiarios: list[dict],
    espera: list[dict],
    no_factibles: list[dict],
    encabezado: list[str],
) -> bytes:
    nombre = NOMBRES_PROGRAMA.get(programa, programa)
    lineas: list[tuple[int, str]] = [
        (18, "PROBOSQUE"),
        (14, "Listas publicadas"),
        (12, f"Convocatoria {convocatoria_id}. Programa: {nombre}"),
    ]
    lineas.extend((12, linea) for linea in encabezado)
    lineas.append((12, ""))
    lineas.append((13, "Personas beneficiarias"))
    if not beneficiarios:
        lineas.append((11, "Sin solicitudes."))
    for item in beneficiarios:
        lineas.append((11, _texto_corto(f"{item['delegacion']}  {item['folio']}  {item['municipio']}  {item['modalidad']}")))
        lineas.append((11, _texto_corto(f"Superficie {item['superficie'] or '—'} ha. Monto {item['monto'] or '—'}.")))
    lineas.append((12, ""))
    lineas.append((13, "Lista de espera"))
    if not espera:
        lineas.append((11, "Sin solicitudes."))
    for item in espera:
        lineas.append((11, _texto_corto(f"{item['lugar'] or '—'}  {item['folio']}  {item['municipio']}  {item['monto'] or '—'}")))
        if item["motivo"]:
            lineas.append((11, _texto_corto(item["motivo"])))
    lineas.append((12, ""))
    lineas.append((13, "No factibles"))
    if not no_factibles:
        lineas.append((11, "Sin solicitudes."))
    for item in no_factibles:
        lineas.append((11, _texto_corto(f"{item['folio']}  {item['municipio']}")))
        if item["motivo"]:
            lineas.append((11, _texto_corto(item["motivo"])))
    return pdf_de_lineas(lineas)


def publicar_listas(
    db: Session,
    convocatoria_id: int,
    cuerpo: PublicarListasEntrada,
    quien: dict,
    operacion_id: str = "",
) -> dict:
    operacion_id = (operacion_id or "").strip()
    if operacion_id and not re.fullmatch(r"[A-Za-z0-9._-]{8,64}", operacion_id):
        raise DatoInvalido("El identificador de operación no es válido")
    if operacion_id:
        previa = db.get(PublicacionOperacion, operacion_id)
        if previa is not None:
            return json.loads(previa.respuesta)
    programa = cuerpo.programa.strip().upper()
    if programa not in NOMBRES_PROGRAMA:
        raise DatoInvalido("El programa no es uno de los cinco")
    vistos = {r.solicitud_id for r in cuerpo.renglones}
    filas = {
        fila.id: fila
        for fila in db.scalars(
            select(Solicitud).where(Solicitud.id.in_(vistos)).order_by(Solicitud.id).with_for_update()
        )
    } if vistos else {}
    resoluciones = {
        item.solicitud_id: item
        for item in db.scalars(
            select(ResolucionComite).where(
                ResolucionComite.solicitud_id.in_(vistos), ResolucionComite.vigente.is_(True)
            )
        )
    } if vistos else {}
    tipo, sesion, acuerdo = cuerpo.tipo.strip(), cuerpo.sesion.strip(), cuerpo.acuerdo.strip()
    nombre = NOMBRES_PROGRAMA[programa]
    motivo_acta = _texto_corto(cuerpo.motivo, 500)
    decisiones = dictaminacion.publicar(
        convocatoria_id,
        programa,
        nombre,
        cuerpo,
        filas,
        resoluciones,
        motivo_acta,
        [_texto_corto(r.motivo, 500) for r in cuerpo.renglones],
    )
    preparados = [
        (filas[d.referencia], renglon, d.resultado, d.aviso, resoluciones.get(d.referencia))
        for d, renglon in zip(decisiones, cuerpo.renglones, strict=True)
    ]
    creados = []
    try:
        for fila, _renglon, resultado, aviso, previa in preparados:
            if previa is not None and previa.resultado == resultado:
                continue
            if previa is not None:
                previa.vigente = False
                db.flush()
            contenido = pdf_de_lineas(
                [
                    (16, "PROBOSQUE"),
                    (13, TITULOS_PUBLICACION[tipo]),
                    (12, f"Folio: {fila.folio or 'Sin folio'}"),
                    (12, f"Programa: {nombre}"),
                    (12, f"Convocatoria: {convocatoria_id}"),
                    (12, f"Sesión {sesion}. Acuerdo {acuerdo}."),
                    (12, aviso),
                ]
            )
            nombre_archivo = f"{uuid4().hex}.pdf"
            ruta = carpeta_solicitud(fila.id) / nombre_archivo
            ruta.write_bytes(contenido)
            creados.append(ruta)
            doc = DocumentoSolicitud(
                solicitud_id=fila.id,
                clase="acuerdo_comite",
                nombre="Resolucion de la lista.pdf",
                titulo="Acuerdo del Comité",
                subido_por=quien["id"],
                ruta=nombre_archivo,
            )
            db.add(doc)
            db.flush()
            db.add(
                ResolucionComite(
                    solicitud_id=fila.id,
                    documento_id=doc.id,
                    vigente=True,
                    resultado=resultado,
                    sesion=sesion,
                    acuerdo=acuerdo,
                    fecha_resolucion=cuerpo.fecha,
                    motivo=aviso[:4000],
                    observaciones=motivo_acta,
                    usuario_id=quien["id"],
                )
            )
            if fila.estado in {"recibida", "dictaminada_juridico", "dictaminada_tecnico"}:
                fila.estado = "resuelta"
            marcar(fila, quien)
        anotar_lista_publicada(
            db,
            programa,
            [
                (fila.id, renglon.monto)
                for fila, renglon, resultado, _aviso, _previa in preparados
                if resultado == "aprobada"
            ],
            sesion,
            acuerdo,
            cuerpo.fecha,
            quien["id"],
            # El ejercicio procede de la fecha del acto enviada por el cliente.
            # No se toma del reloj. Convocatorias expondrá la vigencia por contrato.
            cuerpo.fecha.year,
        )
        beneficiarios = [
            _renglon_publico(fila, renglon)
            for fila, renglon, resultado, _aviso, _previa in preparados
            if resultado == "aprobada"
        ]
        espera = [
            _renglon_publico(fila, renglon)
            for fila, renglon, resultado, _aviso, _previa in preparados
            if resultado == "lista_espera"
        ]
        no_factibles = [
            _renglon_publico(fila, renglon)
            for fila, renglon, resultado, _aviso, _previa in preparados
            if resultado == "no_aprobada"
        ]
        pdf = _pdf_publicacion(
            convocatoria_id,
            programa,
            beneficiarios,
            espera,
            no_factibles,
            [TITULOS_PUBLICACION[tipo], f"Sesión {sesion}. Acuerdo {acuerdo}. {cuerpo.fecha.isoformat()}"],
        )
        respuesta = {
            "programa": programa,
            "nombre_programa": nombre,
            "beneficiarios": beneficiarios,
            "espera": espera,
            "no_factibles": no_factibles,
            "tipo": tipo,
            "sesion": sesion,
            "acuerdo": acuerdo,
            "fecha": cuerpo.fecha.isoformat(),
            "pdf_base64": base64.b64encode(pdf).decode("ascii"),
        }
        if operacion_id:
            db.add(PublicacionOperacion(operacion_id=operacion_id, respuesta=json.dumps(respuesta)))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        for ruta in creados:
            ruta.unlink(missing_ok=True)
        if operacion_id:
            previa = db.get(PublicacionOperacion, operacion_id)
            if previa is not None:
                return json.loads(previa.respuesta)
        raise Conflicto("Una solicitud ya tiene resolución") from exc
    except Exception:
        db.rollback()
        for ruta in creados:
            ruta.unlink(missing_ok=True)
        raise
    return respuesta


def resolver(
    db: Session,
    solicitud_id: int,
    *,
    resultado: str,
    numero_sesion: str,
    acuerdo: str,
    fecha_resolucion: date,
    motivo: str,
    observaciones: str,
    archivo,
    quien: dict,
) -> ResolucionComite:
    fila = db.scalar(select(Solicitud).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not puede_ver(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    if db.scalar(
        select(ResolucionComite.id).where(
            ResolucionComite.solicitud_id == solicitud_id, ResolucionComite.vigente.is_(True)
        )
    ):
        raise Conflicto("La solicitud ya tiene una resolución")
    decision = dictaminacion.resolver(fila, resultado, numero_sesion, acuerdo, motivo)
    contenido = archivo.file.read(20 * 1024 * 1024 + 1)
    if len(contenido) > 20 * 1024 * 1024:
        from app.general.errores import ArchivoDemasiadoGrande

        raise ArchivoDemasiadoGrande("El archivo pasa de 20 MB")
    if not (archivo.filename or "").lower().endswith(".pdf") or not contenido.startswith(b"%PDF-"):
        raise DatoInvalido("La evidencia debe ser un PDF válido")
    nombre = f"{uuid4().hex}.pdf"
    ruta = carpeta_solicitud(solicitud_id) / nombre
    try:
        ruta.write_bytes(contenido)
        doc = DocumentoSolicitud(
            solicitud_id=solicitud_id,
            clase="acuerdo_comite",
            nombre=(archivo.filename or "acuerdo.pdf")[:240],
            titulo="Acuerdo del Comité",
            subido_por=quien["id"],
            ruta=nombre,
        )
        db.add(doc)
        db.flush()
        resolucion = ResolucionComite(
            solicitud_id=solicitud_id,
            documento_id=doc.id,
            vigente=True,
            resultado=decision.resultado,
            sesion=decision.sesion,
            acuerdo=decision.acuerdo,
            fecha_resolucion=fecha_resolucion,
            motivo=motivo.strip(),
            observaciones=observaciones.strip(),
            usuario_id=quien["id"],
        )
        db.add(resolucion)
        fila.estado = "resuelta"
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos"])
        uniformar_nombres(fila)
        db.commit()
        return resolucion
    except IntegrityError as exc:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise Conflicto("La solicitud ya tiene una resolución") from exc
    except Exception:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise
