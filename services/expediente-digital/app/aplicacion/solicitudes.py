"""Casos de uso de la solicitud del expediente.

Coordinan reglas de dominio, persistencia del agregado y documentos generados.
El adaptador HTTP aporta la identidad y traduce los errores de dominio.
"""

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contratos.solicitudes import (
    BorradorRevision,
    ConsultaRequisitosEntrada,
    PersonaEntrada,
    RefrendoEntrada,
    SolicitudEntrada,
    SuperficieAsignadaEntrada,
)
from app.aplicacion.revision import (
    comprobar_versiones,
    finalizar,
    guardar_borradores,
    ids_juridicos,
    revision,
    texto_correccion,
)
from app.general.acceso import puede_editar, puede_ver
from app.general.domicilios import validar_personas as validar_domicilios
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.general.geometria import vertices_de
from app.general.superficie import numero_superficie
from app.infraestructura.geometria import carpeta_solicitud
from app.general.postulacion import (
    datos_tecnicos,
    identidad_cambiada,
    personas_validas,
    validar_envio,
    validar_participacion,
    validar_solicitud,
)
from app.general.requisitos_documentales import requisitos_documentales
from app.infraestructura.documentos.archivos import guardar_pdf_subido
from app.infraestructura.catalogos import postal
from app.infraestructura.clientes import dictaminacion
from app.infraestructura.documentos.acuse import (
    PROGRAMAS,
    asignar_prefolio,
    completar_acuse,
    escribir_acuse,
    escribir_acuse_recepcion,
    pdf_de_lineas,
    texto_fecha,
)
from app.infraestructura.documentos.solicitudes import lineas_dictamen, lineas_visita
from app.infraestructura.documentos.formato_llenado import (
    CLASES as CLASES_LLENADO,
    actualizar_501,
    escribir_formatos,
)
from app.infraestructura.modelos import DocumentoSolicitud, PersonaSolicitud, Refrendo, Solicitud
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.solicitudes import CAMPOS_PERSONA, carga, expedientes, marcar, siguiente_folio
from app.programas.postulacion import postulacion_de


def vista(fila: Solicitud | None, quien: dict) -> Solicitud:
    if fila is None or not puede_ver(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    return fila


def editable(fila: Solicitud, quien: dict) -> Solicitud:
    if not puede_editar(fila, quien):
        raise Conflicto("Esta solicitud ya no se puede modificar")
    return fila


def enviada(fila: Solicitud, quien: dict) -> Solicitud:
    if fila.delegacion != quien["delegacion"] or fila.estado != "enviada":
        raise Conflicto("Solo se recibe o se pide corrección si la solicitud está enviada y es de esa delegación")
    return fila


def conservar_poligono_solicitante(fila: Solicitud) -> None:
    registro = dict(fila.validacion_superficie or {})
    if registro.get("poligono_solicitante") or not fila.wkt:
        return
    registro["poligono_solicitante"] = {
        "superficie_ha": str(fila.superficie_ha) if fila.superficie_ha is not None else None,
        "vertices": vertices_de(fila.wkt),
    }
    fila.validacion_superficie = registro


def marcar_enviada(db: Session, fila: Solicitud, quien: dict) -> None:
    ya_recibida = bool(fila.folio and fila.fecha_recepcion)
    fila.correccion = ""
    fila.fecha_limite_subsanacion = None
    fila.estado = "recibida" if ya_recibida else "enviada"
    marcar(fila, quien)
    if not ya_recibida:
        asignar_prefolio(fila, fila.modificado_en or datetime.utcnow())
    escribir_acuse(db, fila)
    escribir_formatos(db, fila)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)


def preparar_fila(db: Session, fila: Solicitud) -> bool:
    cambio = completar_acuse(db, fila)
    if fila.folio and fila.fecha_recepcion and fila.estado not in {"borrador", "enviada", "subsanacion"}:
        if cambio:
            db.flush()
            db.expire(fila, ["documentos"])
        if not any(documento.clase == "acuse_recepcion" for documento in fila.documentos):
            escribir_acuse_recepcion(db, fila)
            cambio = True
    if cambio:
        db.flush()
        db.expire(fila, ["documentos"])
    if uniformar_nombres(fila):
        cambio = True
    return cambio


def nombre_titular(personas: list[PersonaEntrada]) -> str:
    titular = next((persona for persona in personas if persona.papel == "titular" and persona.nombre.strip()), None)
    if titular is None:
        return "Borrador"
    return " ".join(
        parte for parte in (titular.primer_apellido, titular.segundo_apellido, titular.nombre) if parte.strip()
    ) or "Borrador"


def copiar_solicitud(fila: Solicitud, cuerpo: SolicitudEntrada) -> None:
    fila.etiqueta = cuerpo.etiqueta
    fila.grupo = cuerpo.grupo
    fila.documentacion_en_probosque = cuerpo.documentacion_en_probosque
    fila.declaratoria_sin_litigio = cuerpo.declaratoria_sin_litigio
    fila.aviso_privacidad = cuerpo.aviso_privacidad
    fila.nombre_predio = cuerpo.nombre_predio.strip()
    fila.localidad = cuerpo.localidad.strip()
    fila.programa_manejo = cuerpo.programa_manejo
    fila.tiene_certificado = cuerpo.tiene_certificado
    fila.tipo_certificado = cuerpo.tipo_certificado.strip() if cuerpo.tiene_certificado else ""
    fila.datos_tecnicos = datos_tecnicos(cuerpo.datos_tecnicos)


def copiar_persona(destino: PersonaSolicitud, origen: PersonaEntrada) -> None:
    for campo in CAMPOS_PERSONA:
        valor = getattr(origen, campo)
        if isinstance(valor, str):
            valor = valor.strip()
        setattr(destino, campo, valor)


def guardar_refrendos(db: Session, fila: Solicitud, refrendos: list[RefrendoEntrada]) -> None:
    actuales = {item.anio: item for item in fila.refrendos}
    vistos: set[int] = set()
    for refrendo in refrendos:
        folio = refrendo.folio.strip()
        if not folio:
            continue
        vistos.add(refrendo.anio)
        existente = actuales.get(refrendo.anio)
        if existente is None:
            db.add(Refrendo(solicitud_id=fila.id, anio=refrendo.anio, folio=folio))
        else:
            existente.folio = folio
    for anio, existente in actuales.items():
        if anio not in vistos:
            db.delete(existente)


def guardar_personas(db: Session, fila: Solicitud, personas: list[PersonaEntrada]) -> None:
    actuales = {persona.papel: persona for persona in fila.personas}
    vistos: set[str] = set()
    for persona, nombre in personas_validas(personas):
        vistos.add(persona.papel)
        existente = actuales.get(persona.papel)
        if (
            existente is not None
            and identidad_cambiada(existente, persona)
            and any(d.persona_id == existente.id for d in fila.documentos)
        ):
            existente.papel = f"anterior_{existente.id}"
            existente = None
        if existente is None:
            existente = PersonaSolicitud(solicitud_id=fila.id, papel=persona.papel, nombre=nombre)
            db.add(existente)
        existente.nombre = nombre
        existente.tipo_identificacion = persona.tipo_identificacion
        existente.sin_domicilio = persona.sin_domicilio
        copiar_persona(existente, persona)
    for papel, existente in actuales.items():
        if papel not in vistos and not any(d.persona_id == existente.id for d in fila.documentos):
            db.delete(existente)


def revision_borrador(db: Session, solicitud_id: int, cuerpo: BorradorRevision, quien: dict) -> Solicitud:
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = vista(carga(db, solicitud_id), quien)
    area = quien["puesto"]
    if area == "delegacion":
        enviada(fila, quien)
        campo = "revision_delegacion"
        omitir = {"acuse"}
    else:
        if fila.estado != "recibida":
            raise Conflicto("Solo se revisa una solicitud recibida")
        campo = "revision_juridica"
        omitir = None
    if omitir is None:
        ids = ids_juridicos(fila)
    else:
        ids = {0} | {
            d.id
            for d in fila.documentos
            if d.clase
            not in {
                "fo_pb_501_preliminar",
                "evidencia_visita",
                "informe_visita_diagnostico",
                "informe_visita_acta",
                "minuta_visita",
                "comprobante_visita",
                "acuse",
                "acuse_recepcion",
                *CLASES_LLENADO,
                *omitir,
            }
        }
    setattr(fila, campo, guardar_borradores(getattr(fila, campo), cuerpo.documentos, area, quien["id"], ids))
    db.commit()
    return carga(db, solicitud_id)


def listar(db: Session, quien: dict) -> list[Solicitud]:
    filas = expedientes(db)
    visibles = [fila for fila in filas if puede_ver(fila, quien)]
    if any(preparar_fila(db, fila) for fila in visibles):
        db.commit()
        visibles = [carga(db, fila.id) for fila in visibles]
    return [fila for fila in visibles if fila]


def listar_listas(db: Session, quien: dict) -> list[Solicitud]:
    from app.infraestructura.clientes import dictaminacion

    filas = expedientes(db)
    decisiones = dictaminacion.situaciones(filas)
    return [fila for fila in filas if decisiones[fila.id].en_lista]


def asignar_superficie(db: Session, solicitud_id: int, cuerpo: SuperficieAsignadaEntrada, quien: dict) -> Solicitud:
    from app.infraestructura.clientes import dictaminacion

    fila = carga(db, solicitud_id, bloquear=True)
    if fila is None:
        raise NoEncontrado("La solicitud no está en la lista del ejercicio")
    registro = dict(fila.validacion_superficie or {})
    actual = dict(registro.get("dictamen_superficie") or {})
    actual["superficie_asignada"] = dictaminacion.asignar(fila, cuerpo.superficie)
    registro["dictamen_superficie"] = actual
    fila.validacion_superficie = registro
    marcar(fila, quien)
    db.commit()
    return carga(db, fila.id)


def consultar_requisitos(db: Session, cuerpo: ConsultaRequisitosEntrada, quien: dict) -> list[dict]:
    archivos = []
    personas = cuerpo.solicitud.get("personas") or []
    if cuerpo.solicitud_id:
        fila = editable(vista(carga(db, cuerpo.solicitud_id), quien), quien)
        archivos = fila.documentos
        anteriores = {p.papel: p for p in fila.personas}
        personas = [
            {
                **p,
                "id": anteriores[p["papel"]].id
                if p.get("papel") in anteriores and not identidad_cambiada(anteriores[p["papel"]], p)
                else None,
            }
            for p in personas
            if isinstance(p, dict)
        ]
    return requisitos_documentales(cuerpo.solicitud, personas, archivos, cuerpo.documentos)


def crear(db: Session, cuerpo: SolicitudEntrada, quien: dict) -> Solicitud:
    validar_solicitud(cuerpo)
    validar_domicilios(cuerpo.personas, postal.consultar)
    postulacion_de(cuerpo.programa)
    fila = Solicitud(
        cuenta_id=quien["id"],
        convocatoria_id=cuerpo.convocatoria_id,
        programa=cuerpo.programa,
        nombre_solicitante=nombre_titular(cuerpo.personas),
        municipio=cuerpo.municipio.strip(),
        delegacion=cuerpo.delegacion,
        tipo=cuerpo.tipo,
        modificado_por=quien["id"],
        modificado_en=datetime.utcnow(),
    )
    copiar_solicitud(fila, cuerpo)
    db.add(fila)
    db.flush()
    guardar_personas(db, fila, cuerpo.personas)
    guardar_refrendos(db, fila, cuerpo.refrendos)
    db.commit()
    return carga(db, fila.id)


def detalle(db: Session, solicitud_id: int, quien: dict) -> tuple[Solicitud, str | None]:
    from app.infraestructura.persistencia.solicitudes import siguiente_folio

    fila = vista(carga(db, solicitud_id), quien)
    if preparar_fila(db, fila):
        db.commit()
        fila = vista(carga(db, solicitud_id), quien)
    return fila, None if fila.folio else siguiente_folio(db, fila)


def cambiar(db: Session, solicitud_id: int, cuerpo: SolicitudEntrada, quien: dict) -> Solicitud:
    fila = editable(vista(carga(db, solicitud_id), quien), quien)
    validar_solicitud(cuerpo)
    validar_domicilios(cuerpo.personas, postal.consultar)
    postulacion_de(cuerpo.programa)
    fila.tipo = cuerpo.tipo
    fila.nombre_solicitante = nombre_titular(cuerpo.personas)
    fila.municipio = cuerpo.municipio.strip()
    fila.delegacion = cuerpo.delegacion
    fila.programa = cuerpo.programa
    fila.convocatoria_id = cuerpo.convocatoria_id
    copiar_solicitud(fila, cuerpo)
    guardar_personas(db, fila, cuerpo.personas)
    guardar_refrendos(db, fila, cuerpo.refrendos)
    marcar(fila, quien)
    db.commit()
    return carga(db, fila.id)


def subir(
    db: Session,
    solicitud_id: int,
    clase: str,
    nombre: str,
    persona_id: int,
    archivo,
    quien: dict,
) -> Solicitud:
    from app.general.errores import DatoInvalido
    from app.general.documentos import validar_clase

    fila = editable(vista(carga(db, solicitud_id), quien), quien)
    validar_clase(clase)
    if persona_id and persona_id not in {persona.id for persona in fila.personas}:
        raise DatoInvalido("La persona no está en la solicitud")
    ruta, original = guardar_pdf_subido(fila.id, archivo)
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase=clase,
            nombre=(nombre or original).strip(),
            persona_id=persona_id or None,
            subido_por=quien["id"],
            ruta=ruta,
        )
    )
    marcar(fila, quien)
    db.commit()
    return carga(db, fila.id)


def generar_501_preliminar(db: Session, solicitud_id: int, quien: dict) -> dict:
    import os
    from uuid import uuid4

    from app.infraestructura.documentos.formato_501 import extraer_datos, renderizar_501
    from app.infraestructura.geometria import carpeta_solicitud

    # El bloqueo serializa regeneraciones simultáneas para una solicitud.
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = vista(carga(db, solicitud_id), quien)
    contenido = renderizar_501(extraer_datos(fila))
    documento = next((item for item in fila.documentos if item.clase == "fo_pb_501_preliminar"), None)
    carpeta = carpeta_solicitud(fila.id)
    if documento is None:
        documento = DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="fo_pb_501_preliminar",
            titulo="FO-PB-501 preliminar",
            nombre="FO-PB-501-preliminar.pdf",
            ruta=f"{uuid4().hex}.pdf",
            subido_por=quien["id"] or None,
        )
        db.add(documento)
    temporal = carpeta / f"{uuid4().hex}.tmp"
    try:
        temporal.write_bytes(contenido)
        os.replace(temporal, carpeta / documento.ruta)
        db.commit()
    finally:
        temporal.unlink(missing_ok=True)
    db.refresh(documento)
    return {"id": documento.id, "nombre": documento.nombre}


def aplicar_predio(db: Session, fila: Solicitud, puntos: list[tuple[float, float]]) -> None:
    from sqlalchemy import text

    from app.general.errores import DatoInvalido
    from app.general.geometria import a_wkt, superficie_ha
    from app.infraestructura.geometria import escribir_shapefile

    for lon, lat in puntos:
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise DatoInvalido("El predio tiene que venir en coordenadas geográficas, en grados")
    fila.wkt = a_wkt(puntos)
    fila.superficie_ha = superficie_ha(puntos)
    escribir_shapefile(fila.id, puntos)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("UPDATE solicitud SET geom = ST_GeomFromText(:wkt, 4326) WHERE id = :id"),
            {"wkt": fila.wkt, "id": fila.id},
        )


def poligono(db: Session, solicitud_id: int, cuerpo, quien: dict) -> Solicitud:
    from app.general.errores import DatoInvalido
    from app.general.geometria import anillo

    fila = editable(vista(carga(db, solicitud_id), quien), quien)
    try:
        puntos = anillo(cuerpo.vertices)
    except (ValueError, KeyError, TypeError) as exc:
        raise DatoInvalido("El predio se dibuja con al menos tres puntos") from exc
    aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return carga(db, fila.id)


def shapefile(db: Session, solicitud_id: int, shp, shx, dbf, quien: dict) -> Solicitud:
    from app.general.errores import DatoInvalido
    from app.infraestructura.documentos.archivos import leer_shape
    from app.infraestructura.geometria import leer_shapefile

    fila = editable(vista(carga(db, solicitud_id), quien), quien)
    try:
        puntos = leer_shapefile(leer_shape(shp, ".shp"), leer_shape(shx, ".shx"), leer_shape(dbf, ".dbf"))
    except ValueError as exc:
        raise DatoInvalido(str(exc)) from exc
    aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return carga(db, fila.id)


def solicitud_para_validar(db: Session, solicitud_id: int, quien: dict) -> Solicitud:
    from app.general.errores import SinPermiso

    fila = vista(carga(db, solicitud_id), quien)
    if fila.delegacion != quien["delegacion"] or fila.estado != "recibida":
        raise SinPermiso("Solo la delegación correspondiente puede validar una solicitud recibida")
    return fila


def leer_informe(fila: Solicitud) -> dict:
    from app.general.superficie_solicitud import resumen_superficie

    return {
        "informe": fila.informe_visita,
        "superficie": resumen_superficie(fila),
        "documentos": [
            {"id": doc.id, "nombre": doc.nombre, "clase": doc.clase, "titulo": doc.titulo}
            for doc in fila.documentos
            if doc.clase in {"evidencia_visita", "informe_visita_diagnostico", "informe_visita_acta", "minuta_visita"}
        ],
    }


def escribir_minuta(db: Session, fila: Solicitud, informe: dict, emisor: str) -> None:
    from uuid import uuid4

    from app.infraestructura.documentos.acuse import pdf_de_lineas
    from app.infraestructura.documentos.solicitudes import lineas_visita
    from app.infraestructura.geometria import carpeta_solicitud
    from app.programas.visita import visita_de

    for documento in list(fila.documentos):
        if documento.clase == "minuta_visita":
            db.delete(documento)
    db.flush()
    titulo = "Minuta de revisión de gabinete" if visita_de(fila.programa).gabinete else "Minuta de visita técnica"
    relativo = f"minuta-visita-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(
        pdf_de_lineas(
            lineas_visita(
                fila,
                informe,
                titulo,
                "Visita registrada",
                emisor,
                f"Delegación {fila.delegacion or '-'}",
                "Este documento registra el polígono, la superficie y los datos del terreno que la delegación recaba para el dictamen técnico.",
            )
        )
    )
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="minuta_visita",
            nombre=f"{titulo}.pdf",
            titulo=titulo,
            subido_por=None,
            ruta=relativo,
        )
    )
    db.flush()
    db.expire(fila, ["documentos"])


def guardar_informe_visita(db: Session, solicitud_id: int, cuerpo, quien: dict) -> dict:
    from app.general.errores import DatoInvalido
    from app.general.informe_visita import validar as validar_informe_visita
    from app.general.superficie_solicitud import resumen_superficie
    from app.programas.visita import visita_de

    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = solicitud_para_validar(db, solicitud_id, quien)
    previo = fila.informe_visita or {}
    if cuerpo.version != previo.get("version", 0):
        raise Conflicto("El informe fue modificado; recarga antes de guardar")
    if cuerpo.estado not in {"borrador", "finalizado"}:
        raise DatoInvalido("Estado de informe inválido")
    datos = validar_informe_visita(fila, cuerpo)
    autorizados = {
        doc.id
        for doc in fila.documentos
        if doc.clase in {"evidencia_visita", "informe_visita_diagnostico", "informe_visita_acta", "minuta_visita"}
    }
    if not set(cuerpo.documentos) <= autorizados:
        raise DatoInvalido("El documento no corresponde al expediente")
    if cuerpo.estado == "finalizado" and (
        not cuerpo.tecnico.strip() or (not visita_de(fila.programa).gabinete and cuerpo.fecha_visita is None)
    ):
        raise DatoInvalido("Indica el técnico y la fecha efectiva para finalizar")
    if cuerpo.estado == "finalizado" and not fila.wkt:
        raise DatoInvalido("Falta el polígono de la visita")
    if (
        cuerpo.estado == "finalizado"
        and not visita_de(fila.programa).gabinete
        and resumen_superficie(fila).get("comprobada") is None
    ):
        raise DatoInvalido("Falta la superficie comprobada")
    historial = list(previo.get("historial") or [])
    if previo:
        historial.append({k: v for k, v in previo.items() if k != "historial"})
    fila.informe_visita = {
        "version": cuerpo.version + 1,
        "estado": cuerpo.estado,
        "programa": fila.programa,
        "modalidad": {
            k: v
            for k, v in (fila.datos_tecnicos or {}).items()
            if any(x in k for x in ("modalidad", "preservacion", "mantenimiento"))
        },
        "fecha_visita": cuerpo.fecha_visita.isoformat() if cuerpo.fecha_visita else None,
        "tecnico": cuerpo.tecnico.strip(),
        "observaciones": cuerpo.observaciones.strip(),
        "datos": datos,
        "documentos": list(dict.fromkeys(cuerpo.documentos)),
        "capturista_id": quien["id"],
        "registrado_en": datetime.now(timezone.utc).isoformat(),
        "historial": historial,
    }
    escribir_minuta(db, fila, fila.informe_visita, cuerpo.responsable_nombre.strip())
    db.commit()
    return leer_informe(carga(db, solicitud_id))


def aplicar_shapefile_visita(db: Session, solicitud_id: int, shp, shx, dbf, quien: dict) -> dict:
    from app.general.errores import DatoInvalido
    from app.infraestructura.documentos.archivos import leer_shape
    from app.infraestructura.geometria import leer_shapefile

    fila = solicitud_para_validar(db, solicitud_id, quien)
    try:
        puntos = leer_shapefile(leer_shape(shp, ".shp"), leer_shape(shx, ".shx"), leer_shape(dbf, ".dbf"))
    except ValueError as exc:
        raise DatoInvalido(str(exc)) from exc
    conservar_poligono_solicitante(fila)
    aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return leer_informe(carga(db, solicitud_id))


def aplicar_poligono_visita(db: Session, solicitud_id: int, cuerpo, quien: dict) -> dict:
    from app.general.errores import DatoInvalido
    from app.general.geometria import anillo

    fila = solicitud_para_validar(db, solicitud_id, quien)
    try:
        puntos = anillo(cuerpo.vertices)
    except (ValueError, KeyError, TypeError) as exc:
        raise DatoInvalido("El predio se dibuja con al menos tres puntos") from exc
    conservar_poligono_solicitante(fila)
    aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return leer_informe(carga(db, solicitud_id))


def guardar_documento_informe(db: Session, solicitud_id: int, tipo: str, archivo, quien: dict) -> dict:
    from app.general.errores import DatoInvalido

    fila = solicitud_para_validar(db, solicitud_id, quien)
    if tipo not in {"diagnostico", "acta"}:
        raise DatoInvalido("Tipo de documento inválido")
    ruta, nombre = guardar_pdf_subido(fila.id, archivo)
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase=f"informe_visita_{tipo}",
            nombre=nombre,
            titulo="Diagnóstico técnico" if tipo == "diagnostico" else "Acta o minuta",
            subido_por=quien["id"],
            ruta=ruta,
        )
    )
    db.commit()
    return leer_informe(carga(db, solicitud_id))


def comprobada_valida(cuerpo) -> object:
    from app.general.errores import DatoInvalido
    from app.general.superficie import numero_superficie

    comprobada = numero_superficie(cuerpo.comprobada)
    if cuerpo.comprobada is not None and str(cuerpo.comprobada).strip() and comprobada is None:
        raise DatoInvalido("La superficie comprobada debe ser un número finito no negativo")
    return comprobada


def calcular_superficie(db: Session, solicitud_id: int, cuerpo, quien: dict) -> dict:
    from app.general.superficie_solicitud import resumen_superficie

    fila = solicitud_para_validar(db, solicitud_id, quien)
    return resumen_superficie(fila, comprobada_valida(cuerpo))


def guardar_evidencia(db: Session, solicitud_id: int, archivo, quien: dict) -> Solicitud:
    fila = solicitud_para_validar(db, solicitud_id, quien)
    ruta, nombre = guardar_pdf_subido(fila.id, archivo)
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="evidencia_visita",
            nombre=nombre,
            titulo="Evidencia o diagnóstico de visita",
            subido_por=quien["id"],
            ruta=ruta,
        )
    )
    db.commit()
    return carga(db, fila.id)


def validar_superficie(db: Session, solicitud_id: int, cuerpo, quien: dict) -> dict:
    from app.general.errores import DatoInvalido
    from app.general.superficie import numero_superficie
    from app.general.superficie_solicitud import (
        limite_superficie,
        resumen_superficie,
        superficie_declarada,
    )

    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = solicitud_para_validar(db, solicitud_id, quien)
    comprobada = comprobada_valida(cuerpo)
    rechazo = limite_superficie(fila, comprobada)
    if rechazo:
        raise DatoInvalido(rechazo)
    resumen = resumen_superficie(fila, comprobada)
    observaciones = cuerpo.observaciones.strip()
    if resumen["resultado"] in {"deficit", "excedente"} and not observaciones:
        raise DatoInvalido("Escribe las observaciones técnicas")
    clave, declarada = superficie_declarada(fila)
    registro = dict(fila.validacion_superficie or {})
    historial = list(registro.get("historial") or [])
    if registro.get("fecha_validacion"):
        historial.append(
            {
                k: registro.get(k)
                for k in (
                    "campo_declarado",
                    "declarada",
                    "geografica_inicial",
                    "comprobada",
                    "resultado",
                    "observaciones",
                    "responsable_id",
                    "fecha_validacion",
                )
            }
        )
    registro["historial"] = historial
    registro.setdefault("campo_declarado", clave)
    registro.setdefault("declarada", str(declarada) if declarada is not None else None)
    registro.setdefault(
        "geografica_inicial",
        str(fila.superficie_ha) if fila.wkt and numero_superficie(fila.superficie_ha) is not None else None,
    )
    registro.update(
        {
            "comprobada": str(comprobada) if comprobada is not None else None,
            "resultado": resumen["resultado"],
            "observaciones": observaciones,
            "responsable_id": quien["id"],
            "fecha_validacion": datetime.now(timezone.utc).isoformat(),
        }
    )
    fila.validacion_superficie = registro
    db.commit()
    return resumen_superficie(fila)


def dictamen_juridico(db: Session, solicitud_id: int, procede: str, documentos: str, emisor: str, quien: dict) -> Solicitud:
    from app.contratos.solicitudes import MarcaDocumento

    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = vista(carga(db, solicitud_id), quien)
    decision = dictaminacion.juridico(fila, procede)
    marca = decision.marca
    try:
        crudas = json.loads(documentos or "[]")
        marcas = [MarcaDocumento(**item) for item in crudas]
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        from app.general.errores import DatoInvalido

        raise DatoInvalido("La revisión de documentos no se pudo leer") from exc
    comprobar_versiones(fila.revision_juridica, marcas)
    revisiones = revision(fila, marcas, decision.error_documento, solo_juridico=True)
    fila.revision_juridica = finalizar(fila.revision_juridica, revisiones, "unidad_juridica", quien["id"])
    for documento in list(fila.documentos):
        if documento.clase == "fo_pb_505":
            db.delete(documento)
    db.flush()
    relativo = f"dictamen-juridico-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(
        pdf_de_lineas(lineas_dictamen(fila, revisiones, marca, emisor.strip(), decision.criterio))
    )
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="fo_pb_505",
            nombre="Dictamen jurídico.pdf",
            titulo="Dictamen jurídico",
            subido_por=quien["id"],
            ruta=relativo,
        )
    )
    fila.dictamen_juridico = marca
    fila.estado = decision.estado
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return carga(db, fila.id)


def dictamen_tecnico(
    db: Session,
    solicitud_id: int,
    *,
    marca: str,
    superficie_factible: str,
    justificacion_superficie: str,
    fundamentacion: str,
    excepciones: str,
    superficie_arbolada: str,
    anp_federal: str,
    aprovechamiento_permitido: str,
    sobreposicion_gabinete: str,
    puntuacion: str,
    conceptos: str,
    emisor: str,
    quien: dict,
) -> Solicitud:
    fila = vista(carga(db, solicitud_id, bloquear=True), quien)
    decision = dictaminacion.tecnico(
        fila,
        marca=marca,
        superficie_factible=superficie_factible,
        justificacion=justificacion_superficie,
        puntuacion=puntuacion,
        conceptos=conceptos,
        arbolada=superficie_arbolada,
        anp=anp_federal,
        aprovechamiento=aprovechamiento_permitido,
        sobreposicion=sobreposicion_gabinete,
    )
    valor, superficie = decision.marca, decision.superficie
    gabinete = decision.gabinete.model_dump(exclude_none=True)
    for documento in list(fila.documentos):
        if documento.clase == "dictamen_tecnico":
            db.delete(documento)
    db.flush()
    conclusion = "Factible" if valor == "factible" else "No factible"
    informe = dict(fila.informe_visita or {})
    informe["tecnico"] = (fila.informe_visita or {}).get("tecnico") or ""
    relativo = f"dictamen-tecnico-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(
        pdf_de_lineas(
            lineas_visita(
                fila,
                informe,
                "Dictamen técnico",
                f"{conclusion}. Superficie factible: {superficie if superficie is not None else 'Sin superficie'} ha. {('Superficies excluidas: ' + str(numero_superficie(justificacion_superficie)) + ' ha.') if numero_superficie(justificacion_superficie) is not None else justificacion_superficie.strip()}".strip(),
                emisor.strip() or "Área técnica",
                "Área responsable del programa",
                "Este documento evalúa las condiciones del predio con el polígono de campo, la superficie comprobada y el diagnóstico de la delegación, y determina si la solicitud es factible.",
            )
        )
    )
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="dictamen_tecnico",
            nombre="Dictamen técnico.pdf",
            titulo="Dictamen técnico",
            subido_por=quien["id"],
            ruta=relativo,
        )
    )
    fila.dictamen_tecnico = valor
    registro = dict(fila.validacion_superficie or {})
    registro["dictamen_superficie"] = {
        "superficie_factible": str(superficie) if superficie is not None else None,
        "justificacion": justificacion_superficie.strip(),
        "fundamentacion": fundamentacion.strip(),
        "excepciones": excepciones.strip(),
        "responsable_id": quien["id"],
        "fecha_dictamen": datetime.now(timezone.utc).isoformat(),
        **gabinete,
    }
    fila.validacion_superficie = registro
    fila.estado = decision.estado
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return carga(db, fila.id)


def programar_visita(db: Session, solicitud_id: int, cuerpo, quien: dict) -> Solicitud:
    from app.general.errores import DatoInvalido
    from app.programas.visita import visita_de

    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = vista(carga(db, solicitud_id), quien)
    if visita_de(fila.programa).gabinete:
        raise Conflicto("Este programa no utiliza la cita de campo")
    if fila.estado not in {"recibida", "dictaminada_juridico", "dictaminada_tecnico"}:
        raise Conflicto("La solicitud debe estar recibida y en revisión")
    lugar = cuerpo.lugar.strip()
    if not lugar or len(lugar) > 200:
        raise DatoInvalido("Registra el lugar de encuentro")
    hora = cuerpo.hora.strip()
    if hora and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", hora):
        raise DatoInvalido("La hora debe tener formato HH:MM")
    anterior = dict(fila.cita_visita or {})
    if (
        anterior
        and fila.fecha_visita == cuerpo.fecha
        and fila.lugar_visita == lugar
        and anterior.get("hora", "") == hora
        and anterior.get("tecnico", "") == cuerpo.tecnico.strip()
        and anterior.get("indicaciones", "") == cuerpo.indicaciones.strip()
    ):
        return fila
    historial = list(anterior.get("historial") or [])
    if fila.fecha_visita or fila.lugar_visita:
        historial.append(
            {
                "fecha": fila.fecha_visita.isoformat() if fila.fecha_visita else None,
                "lugar": fila.lugar_visita,
                **{k: v for k, v in anterior.items() if k != "historial"},
            }
        )
    fila.fecha_visita = cuerpo.fecha
    fila.lugar_visita = lugar
    ahora = datetime.now(timezone.utc)
    responsable = cuerpo.responsable_nombre.strip() or f'Usuario {quien["id"]}'
    import textwrap

    lineas = [
        (18, "PROBOSQUE"),
        (13, "Comprobante provisional de programación de visita"),
        (10, "PROPUESTA PENDIENTE DE VALIDACIÓN INSTITUCIONAL"),
        (10, "Este documento acredita la programación, no la realización de la visita."),
        (11, f'Folio: {fila.folio or "Sin folio"}'),
        (11, f"Programa: {PROGRAMAS.get(fila.programa, fila.programa)}"),
        (11, f"Interesado: {fila.nombre_solicitante}"),
        (11, f"Predio: {fila.nombre_predio}"),
        (11, f"Municipio: {fila.municipio}"),
        (11, f"Delegación: {fila.delegacion}"),
        (11, f'Fecha de visita: {cuerpo.fecha.strftime("%d/%m/%Y")}'),
        (11, f"Lugar: {lugar}"),
        (11, f'Hora: {hora or "No indicada"}'),
        (11, f'Técnico asignado: {cuerpo.tecnico.strip() or "No indicado"}'),
        (11, f"Responsable: {responsable}"),
        (11, f"Emisión: {texto_fecha(ahora)} (Ciudad de México)"),
        *[(11, x) for x in textwrap.wrap("Indicaciones: " + (cuerpo.indicaciones.strip() or "Sin indicaciones"), 85)],
    ]
    relativo = f"visita-{uuid4().hex}.pdf"
    ruta = carpeta_solicitud(fila.id) / relativo
    lineas = [(tam, parte) for tam, texto in lineas for parte in (textwrap.wrap(texto, 85) or [""])]
    ruta.write_bytes(pdf_de_lineas(lineas))
    documento = DocumentoSolicitud(
        solicitud_id=fila.id,
        clase="comprobante_visita",
        titulo="Comprobante provisional de visita",
        nombre="Comprobante provisional de visita.pdf",
        ruta=relativo,
        subido_por=quien["id"],
    )
    db.add(documento)
    try:
        db.flush()
        fila.cita_visita = {
            "hora": hora,
            "tecnico": cuerpo.tecnico.strip(),
            "indicaciones": cuerpo.indicaciones.strip(),
            "responsable_id": quien["id"],
            "responsable_nombre": responsable,
            "modificado_en": ahora.isoformat(),
            "comprobante_id": documento.id,
            "historial": historial,
        }
        marcar(fila, quien)
        db.commit()
    except Exception:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise
    return carga(db, solicitud_id)


def guardar_comprobante(db: Session, solicitud_id: int, cuerpo, quien: dict) -> Solicitud:
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = vista(carga(db, solicitud_id), quien)
    enviada(fila, quien)
    quien_recibio = cuerpo.quien_recibio.strip()
    lugar = (fila.nombre_predio or "").strip() or (fila.municipio or "").strip()
    if cuerpo.fecha_visita < datetime.now(ZoneInfo("America/Mexico_City")).date():
        raise DatoInvalido("La fecha de la visita es hoy o un día posterior")
    if not quien_recibio or not lugar:
        raise DatoInvalido("Faltan quien recibió o el nombre del predio")
    folio = siguiente_folio(db, fila)
    comprobar_versiones(fila.revision_delegacion, cuerpo.documentos)
    revisiones = revision(
        fila,
        cuerpo.documentos,
        "Hay apartados marcados con tache. Esos se envían con Pedir corrección",
        {"acuse"},
    )
    fila.revision_delegacion = finalizar(fila.revision_delegacion, revisiones, "delegacion", quien["id"])
    fila.folio = folio
    fila.quien_recibio = quien_recibio
    fila.fecha_recepcion = date.today()
    fila.observaciones = cuerpo.observaciones.strip()
    fila.lugar_visita = lugar
    fila.fecha_visita = cuerpo.fecha_visita
    fila.estado = "recibida"
    marcar(fila, quien)
    escribir_acuse_recepcion(db, fila)
    actualizar_501(db, fila)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return carga(db, fila.id)


def pedir_correccion(db: Session, solicitud_id: int, cuerpo, quien: dict) -> Solicitud:
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = vista(carga(db, solicitud_id), quien)
    if cuerpo.origen == "visita":
        if fila.estado != "recibida" or (fila.dictamen_juridico or "").strip() or fila.delegacion != quien["delegacion"]:
            raise Conflicto(
                "La corrección de la visita se pide con la solicitud recibida, de esa delegación y sin dictamen jurídico"
            )
        texto = cuerpo.correccion.strip()
        if not texto:
            raise DatoInvalido("Escribe la corrección de la visita")
        fila.correccion = texto
        fila.fecha_limite_subsanacion = cuerpo.fecha_limite
        fila.estado = "subsanacion"
        marcar(fila, quien)
        db.commit()
        return carga(db, fila.id)
    enviada(fila, quien)
    comprobar_versiones(fila.revision_delegacion, cuerpo.documentos)
    marcas = revision(fila, cuerpo.documentos, omitir={"acuse"})
    if any(not marca["correcto"] and not marca.get("nota_subsanacion") for marca in marcas):
        raise DatoInvalido("Escribe las observaciones de cada apartado no aprobado")
    texto = texto_correccion(cuerpo.correccion, marcas)
    if not texto:
        raise DatoInvalido("Escribe la corrección general o qué tiene mal el documento")
    fila.revision_delegacion = finalizar(fila.revision_delegacion, marcas, "delegacion", quien["id"], subsanacion=True)
    fila.correccion = texto
    fila.fecha_limite_subsanacion = cuerpo.fecha_limite
    fila.estado = "subsanacion"
    marcar(fila, quien)
    db.commit()
    return carga(db, fila.id)


def enviar(db: Session, solicitud_id: int, cuerpo, quien: dict) -> Solicitud:
    fila = editable(vista(carga(db, solicitud_id), quien), quien)
    validar_domicilios(fila.personas, postal.consultar)
    validar_participacion(fila)
    requisitos = requisitos_documentales(fila, fila.personas, fila.documentos, cuerpo.documentos)
    validar_envio(fila, requisitos)
    convenio = postulacion_de(fila.programa).validar_convenio
    if convenio:
        convenio(fila.datos_tecnicos or {}, numero_superficie(fila.superficie_ha))
    marcar_enviada(db, fila, quien)
    db.commit()
    return carga(db, fila.id)


def propuesta_listas(db: Session, convocatoria_id: int | None) -> dict:
    from app.infraestructura.clientes.propuestas import propuestas
    from app.infraestructura.persistencia.presupuesto import saldos_disponibles
    from app.infraestructura.persistencia.solicitudes import para_propuesta

    return propuestas(para_propuesta(db, convocatoria_id), saldos_disponibles(db))


def parametros_visita(db: Session, solicitud_id: int, cuerpo, quien: dict) -> dict:
    from app.infraestructura.clientes import dictaminacion
    from app.infraestructura.persistencia.solicitudes import para_parametros

    fila = vista(para_parametros(db, solicitud_id), quien)
    return dictaminacion.parametros(fila, cuerpo.medicion)


def archivo_descargable(db: Session, solicitud_id: int, archivo_id: int, quien: dict) -> tuple[Path, str]:
    from app.general.acceso_documentos import puede_bajar
    from app.infraestructura.geometria import carpeta_solicitud

    fila = carga(db, solicitud_id)
    if fila is None:
        raise NoEncontrado("La solicitud no existe")
    archivo = next((item for item in fila.documentos if item.id == archivo_id), None)
    if archivo is None or not puede_bajar(fila, archivo, quien):
        raise NoEncontrado("El archivo no está")
    return carpeta_solicitud(fila.id) / archivo.ruta, archivo.nombre or "documento.pdf"


def consultar_informe(db: Session, solicitud_id: int, quien: dict) -> dict:
    return leer_informe(vista(carga(db, solicitud_id), quien))


def paquete_shapefile(db: Session, solicitud_id: int, quien: dict) -> bytes:
    from app.infraestructura.documentos.shapefile import paquete

    fila = vista(carga(db, solicitud_id), quien)
    contenido = paquete(fila.id)
    if contenido is None:
        raise NoEncontrado("Esta solicitud no tiene shapefile")
    return contenido
