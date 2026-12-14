import base64
from datetime import date
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.acuse import PROGRAMAS as NOMBRES_PROGRAMA
from app.acuse import pdf_de_lineas
from app.actor import actor, exige
from app.config import settings
from app.db import sesion
from app.geometria import carpeta_solicitud
from app.modelos import DocumentoSolicitud, ResolucionComite, Solicitud
from app.nombres import uniformar_nombres
from app.presupuesto import anotar_lista_publicada
from app.solicitudes import ESTADOS_LISTA, carga, dictamenes_listos, marcar, puede_ver, serializar
from app.superficie import numero_superficie

router = APIRouter(prefix="/interno/v1/comite", tags=["comite"])
RESULTADOS = {"aprobada", "lista_espera", "no_aprobada"}
LISTAS = (
    ("aprobada", "Aprobada con asignación de recursos"),
    ("lista_espera", "Aprobada sin asignación de recursos. Lista de espera"),
    ("no_aprobada", "No aprobada"),
)


def resultados_permitidos(juridico: str, tecnico: str) -> set[str]:
    if juridico == "no_procedente":
        return {"no_aprobada"}
    if juridico != "procedente":
        return set()
    if tecnico == "no_factible":
        return {"no_aprobada"}
    return RESULTADOS.copy() if tecnico == "factible" else set()


def datos_resolucion(fila: ResolucionComite | None):
    if fila is None:
        return None
    return {"id": fila.id, "solicitud_id": fila.solicitud_id, "documento_id": fila.documento_id,
            "resultado": fila.resultado, "sesion": fila.sesion, "acuerdo": fila.acuerdo,
            "fecha_resolucion": fila.fecha_resolucion.isoformat(), "motivo": fila.motivo,
            "observaciones": fila.observaciones, "usuario_id": fila.usuario_id,
            "creado_en": fila.creado_en.isoformat()}


class RenglonLista(BaseModel):
    solicitud_id: int
    corte: str
    modalidad: str = ""
    superficie: str | None = None
    monto: str | None = None
    motivo: str = ""
    lugar: int | None = None


class AsientoAcuse(BaseModel):
    id: str
    presencia: str = ""
    voto: str = ""


class AcuseEntrada(BaseModel):
    programa: str
    sesion: str = ""
    acuerdo: str = ""
    fecha: str = ""
    asientos: list[AsientoAcuse] = []


ASIENTOS_SESION = {
    "CC": {
        "votos": [("presidencia", "Presidencia"), ("secretaria", "Secretaría técnica"), ("conafor", "CONAFOR"), ("semarnat", "SEMARNAT"), ("chapingo", "Universidad Autónoma Chapingo"), ("colegio", "Colegio de Profesionistas Forestales"), ("ampf", "Asociación Mexicana de Profesionales Forestales"), ("pmc", "Programa Mexicano del Carbono"), ("ejidos", "Ejidos, comunes y productores forestales")],
        "voz": [("contraloria", "Contraloría"), ("finanzas", "Finanzas"), ("juridica", "Unidad Jurídica"), ("coordinacion", "Coordinación de delegaciones"), ("area", "Área del programa")],
    },
    "RHF": {
        "votos": [("presidencia", "Presidencia"), ("secretaria", "Secretaría técnica"), ("conafor", "CONAFOR"), ("semarnat", "SEMARNAT"), ("chapingo", "Universidad Autónoma Chapingo"), ("uaemex", "Universidad Autónoma del Estado de México"), ("ejidos", "Ejidos, comunes y productores forestales")],
        "voz": [("contraloria", "Contraloría"), ("finanzas", "Finanzas"), ("juridica", "Unidad Jurídica"), ("coordinacion", "Coordinación de delegaciones"), ("area", "Área del programa")],
    },
    "PS": {
        "votos": [("presidencia", "Presidencia"), ("secretaria", "Secretaría técnica"), ("conafor", "CONAFOR"), ("semarnat", "SEMARNAT"), ("chapingo", "Universidad Autónoma Chapingo"), ("uaemex", "Universidad Autónoma del Estado de México"), ("ejidos", "Ejidos, comunes y productores forestales")],
        "voz": [("contraloria", "Contraloría"), ("finanzas", "Finanzas"), ("juridica", "Unidad Jurídica"), ("coordinacion", "Coordinación de delegaciones"), ("area", "Área del programa")],
    },
    "MFS": {
        "votos": [("presidencia", "Presidencia"), ("secretaria", "Secretaría técnica"), ("conafor", "CONAFOR"), ("semarnat", "SEMARNAT"), ("colegio", "Colegio de Profesionistas Forestales"), ("ampf", "Asociación Mexicana de Profesionales Forestales"), ("ejidos", "Ejidos, comunes y productores forestales"), ("camara", "Cámara Nacional de la Industria Maderera"), ("uaemex", "Universidad Autónoma del Estado de México")],
        "voz": [("contraloria", "Contraloría"), ("finanzas", "Finanzas"), ("juridica", "Unidad Jurídica"), ("proteccion", "Dirección de Protección Forestal"), ("coordinacion", "Coordinación de delegaciones"), ("area", "Área del programa")],
    },
    "PSA": {"votos": [], "voz": [], "reglamento": True},
}
VOTOS_ACUSE = {"aprueba": "Aprueba", "no_aprueba": "No aprueba", "abstencion": "Abstención"}


def _marcas_acuse(cuerpo: AcuseEntrada) -> dict[str, tuple[str, str]]:
    marcas: dict[str, tuple[str, str]] = {}
    for item in cuerpo.asientos:
        presencia = item.presencia if item.presencia in {"estuvo", "no_estuvo"} else ""
        voto = item.voto if item.voto in VOTOS_ACUSE else ""
        marcas[item.id] = (presencia, voto if presencia == "estuvo" else "")
    return marcas


def pdf_acuse(cuerpo: AcuseEntrada) -> bytes:
    programa = (cuerpo.programa or "").strip().upper()
    comite = ASIENTOS_SESION.get(programa)
    if comite is None:
        raise HTTPException(status_code=422, detail="El programa no tiene sesión de comité")
    if not cuerpo.sesion.strip() or not cuerpo.acuerdo.strip() or not cuerpo.fecha.strip():
        raise HTTPException(status_code=422, detail="Faltan la sesión, el acuerdo o la fecha")
    if len(cuerpo.sesion.strip()) > 120 or len(cuerpo.acuerdo.strip()) > 120:
        raise HTTPException(status_code=422, detail="La sesión o el acuerdo pasa de 120 caracteres")
    try:
        dia = date.fromisoformat(cuerpo.fecha.strip())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="La fecha del acta no es válida") from exc
    marcas = _marcas_acuse(cuerpo)
    nombre = NOMBRES_PROGRAMA.get(programa, programa)
    lineas: list[tuple[int, str]] = [
        (18, "PROBOSQUE"),
        (14, "Acuse de la sesión"),
        (12, "Asistencia y votación del comité"),
        (12, ""),
        (12, f"Programa: {nombre}"),
        (12, f"Sesión: {_texto_corto(cuerpo.sesion.strip(), 80)}"),
        (12, f"Acuerdo: {_texto_corto(cuerpo.acuerdo.strip(), 80)}"),
        (12, f"Fecha del acta: {dia.strftime('%d/%m/%Y')}"),
        (12, ""),
    ]
    if comite.get("reglamento"):
        if marcas.get("reglamento", ("", ""))[0] != "estuvo":
            raise HTTPException(status_code=422, detail="El acuse exige el quórum del reglamento interno")
        lineas.append((12, "El quórum del reglamento interno quedó registrado."))
        lineas.append((11, "Las reglas no publican los asientos de este comité."))
        return pdf_de_lineas(lineas)
    votos = comite["votos"]
    minimo = len(votos) // 2 + 1
    presentes = sum(1 for clave, _ in votos if marcas.get(clave, ("", ""))[0] == "estuvo")
    aprueban = sum(1 for clave, _ in votos if marcas.get(clave) == ("estuvo", "aprueba"))
    en_contra = sum(1 for clave, _ in votos if marcas.get(clave) == ("estuvo", "no_aprueba"))
    abstenciones = sum(1 for clave, _ in votos if marcas.get(clave) == ("estuvo", "abstencion"))
    obligados = all(marcas.get(clave, ("", ""))[0] == "estuvo" for clave in ("presidencia", "secretaria", "contraloria"))
    if presentes < minimo or not obligados or aprueban < minimo:
        raise HTTPException(status_code=422, detail="La sesión no tiene las aprobaciones para el acuse")
    lineas.extend([
        (12, f"Presentes con voto: {presentes} de {len(votos)}. La mitad más uno es {minimo}."),
        (12, f"Aprueban {aprueban}. No aprueban {en_contra}. Abstenciones {abstenciones}."),
        (12, ""),
        (13, "Voto"),
    ])
    for clave, titulo in votos:
        presencia, voto = marcas.get(clave, ("", ""))
        if presencia == "estuvo":
            texto = f"{titulo}: Estuvo. {VOTOS_ACUSE.get(voto, 'Sin voto')}."
        elif presencia == "no_estuvo":
            texto = f"{titulo}: No estuvo."
        else:
            texto = f"{titulo}: Sin registro."
        lineas.append((11, _texto_corto(texto, 90)))
    lineas.append((12, ""))
    lineas.append((13, "Voz, sin voto"))
    for clave, titulo in comite["voz"]:
        presencia = marcas.get(clave, ("", ""))[0]
        estado = "Estuvo" if presencia == "estuvo" else "No estuvo" if presencia == "no_estuvo" else "Sin registro"
        lineas.append((11, _texto_corto(f"{titulo}: {estado}.", 90)))
    return pdf_de_lineas(lineas)


@router.post("/acuse")
def acuse_sesion(cuerpo: AcuseEntrada, quien: dict = Depends(actor)):
    acceso(quien)
    contenido = pdf_acuse(cuerpo)
    destino = Path(settings.archivos_dir) / "comite"
    destino.mkdir(parents=True, exist_ok=True)
    nombre = f"acuse-sesion-{cuerpo.programa.strip().lower()}.pdf"
    (destino / nombre).write_bytes(contenido)
    return Response(content=contenido, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nombre}"'})


class PublicarListasEntrada(BaseModel):
    programa: str
    renglones: list[RenglonLista] = []
    tipo: str = "primera"
    sesion: str = ""
    acuerdo: str = ""
    fecha: date | None = None
    motivo: str = ""
    audiencia: bool = False


CORTES = {"beneficiario": "aprobada", "espera": "lista_espera", "no_factible": "no_aprobada"}
TIPOS_PUBLICACION = {"primera", "asignacion_posterior", "reasignacion", "correccion"}
TITULOS_PUBLICACION = {
    "primera": "Primera publicación",
    "asignacion_posterior": "Asignación posterior",
    "reasignacion": "Reasignación",
    "correccion": "Corrección",
}
ESTADOS_DESPUES = {"formalizada", "seguimiento", "cerrada", "archivada"}
AVISO = {
    "aprobada": "incluye esta solicitud como persona beneficiaria",
    "lista_espera": "deja esta solicitud en espera",
    "no_aprobada": "no aprueba esta solicitud",
}


def acceso(quien: dict):
    exige(quien, {"comite"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


@router.get("/solicitudes")
def bandeja(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    filas = db.scalars(select(Solicitud).order_by(Solicitud.id.desc())).all()
    resoluciones = {r.solicitud_id: r for r in db.scalars(select(ResolucionComite).where(ResolucionComite.vigente.is_(True))).all()}
    return [{**serializar(f, quien), "nombre_solicitante": f.nombre_solicitante,
             "resolucion": datos_resolucion(resoluciones.get(f.id)),
             "resultados_permitidos": sorted(resultados_permitidos(f.dictamen_juridico, f.dictamen_tecnico))}
            for f in filas if puede_ver(f, quien) and dictamenes_listos(f)]


@router.get("/solicitudes/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    fila = carga(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    resolucion = db.scalar(select(ResolucionComite).where(ResolucionComite.solicitud_id == solicitud_id, ResolucionComite.vigente.is_(True)))
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante,
            "resolucion": datos_resolucion(resolucion),
            "resultados_permitidos": sorted(resultados_permitidos(fila.dictamen_juridico, fila.dictamen_tecnico))}


@router.get("/convocatorias/{convocatoria_id}/lista")
def lista_pdf(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    filas = [fila for fila in db.scalars(select(Solicitud).where(Solicitud.convocatoria_id == convocatoria_id)).all() if puede_ver(fila, quien)]
    if not filas:
        raise HTTPException(status_code=404, detail="Esta convocatoria no tiene solicitudes en el comité")
    resoluciones = {
        item.solicitud_id: item
        for item in db.scalars(select(ResolucionComite).where(ResolucionComite.solicitud_id.in_([fila.id for fila in filas]), ResolucionComite.vigente.is_(True))).all()
    }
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
            texto = " ".join(f"{fila.folio or 'Sin folio'}  {fila.nombre_solicitante}  {fila.nombre_predio or 'Sin predio'}  {fila.municipio}".split())
            lineas.append((11, texto[:90]))
        lineas.append((12, ""))
    contenido = pdf_de_lineas(lineas)
    return Response(content=contenido, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=resultados-comite.pdf"})


def _texto_corto(texto: str, tope: int = 90) -> str:
    limpio = " ".join((texto or "").split())
    return (limpio[:tope] + "...") if len(limpio) > tope else limpio


def _numero_lista(texto: str | None):
    if texto is None or not str(texto).strip():
        return None
    return numero_superficie(str(texto).strip().replace(",", "."))


def _renglon_publico(fila: Solicitud, renglon: RenglonLista) -> dict:
    return {
        "folio": fila.folio or "Sin folio",
        "municipio": fila.municipio or "",
        "delegacion": fila.delegacion or "Sin delegación",
        "modalidad": _texto_corto(renglon.modalidad or "N/A", 120),
        "superficie": None if _numero_lista(renglon.superficie) is None else str(_numero_lista(renglon.superficie)),
        "monto": None if _numero_lista(renglon.monto) is None else str(_numero_lista(renglon.monto)),
        "motivo": _texto_corto(renglon.motivo, 500),
        "lugar": renglon.lugar,
    }


def _pdf_publicacion(convocatoria_id: int, programa: str, beneficiarios: list[dict], espera: list[dict], no_factibles: list[dict], encabezado: list[str]) -> bytes:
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


def _validar_lugar(tipo: str, fila: Solicitud, previa: ResolucionComite | None, resultado: str) -> None:
    if previa is not None and previa.resultado != resultado and fila.estado in ESTADOS_DESPUES:
        raise HTTPException(status_code=409, detail="Esta solicitud ya avanzó después de la publicación y esta lista no cambia su lugar")
    if previa is None:
        if tipo in {"reasignacion", "correccion"}:
            raise HTTPException(status_code=409, detail="Esta solicitud no estaba en la lista publicada")
        return
    if previa.resultado == resultado:
        return
    if tipo == "primera":
        raise HTTPException(status_code=409, detail="Ya hay una lista publicada. Otra lista se publica con otra sesión")
    if tipo == "reasignacion":
        if {previa.resultado, resultado} != {"aprobada", "lista_espera"}:
            raise HTTPException(status_code=409, detail="La reasignación solo mueve entre personas beneficiarias y la lista de espera")
        return
    if tipo == "asignacion_posterior":
        if previa.resultado == "lista_espera" and resultado == "aprobada":
            return
        raise HTTPException(status_code=409, detail="Ese cambio de lugar se publica como reasignación o como corrección")
    if tipo != "correccion":
        raise HTTPException(status_code=422, detail="El tipo de publicación no es válido")


def _aviso_publicacion(tipo: str, nombre: str, resultado: str, acuerdo: str, motivo_acta: str, motivo_lista: str, programa: str) -> str:
    lugar = AVISO[resultado]
    if tipo == "primera":
        aviso = f"La lista publicada de {nombre} {lugar}."
    elif tipo == "asignacion_posterior":
        aviso = f"La asignación posterior del acuerdo {acuerdo}, de {nombre}, {lugar}."
    elif tipo == "reasignacion":
        aviso = f"La reasignación del acuerdo {acuerdo}, de {nombre}, {lugar}."
        if resultado == "aprobada":
            aviso = f"{aviso} La firma tiene como límite el último día hábil de septiembre de 2026."
        if programa == "PSA":
            aviso = f"{aviso} El reintegro queda en la cuenta del fideicomiso."
    else:
        aviso = f"La corrección del acuerdo {acuerdo}, de {nombre}, {lugar}."
    if motivo_acta and tipo != "primera":
        aviso = f"{aviso} {motivo_acta}"
    if motivo_lista and resultado != "aprobada":
        aviso = f"{aviso} {motivo_lista}"
    return aviso


@router.post("/convocatorias/{convocatoria_id}/publicar-listas")
def publicar_listas(
    convocatoria_id: int,
    cuerpo: PublicarListasEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso(quien)
    programa = cuerpo.programa.strip().upper()
    if programa not in NOMBRES_PROGRAMA:
        raise HTTPException(status_code=422, detail="El programa no es uno de los cinco")
    vistos: set[int] = set()
    for renglon in cuerpo.renglones:
        if renglon.solicitud_id in vistos:
            raise HTTPException(status_code=422, detail="La lista repite una solicitud")
        vistos.add(renglon.solicitud_id)
        if renglon.corte not in CORTES:
            raise HTTPException(status_code=422, detail="El resultado de la lista no es válido")
    filas = {
        fila.id: fila
        for fila in db.scalars(select(Solicitud).where(Solicitud.id.in_(vistos)).with_for_update()).all()
    } if vistos else {}
    if len(filas) != len(vistos):
        raise HTTPException(status_code=404, detail="Una solicitud de la lista no existe")
    tipo = cuerpo.tipo.strip()
    sesion = cuerpo.sesion.strip()
    acuerdo = cuerpo.acuerdo.strip()
    motivo_acta = _texto_corto(cuerpo.motivo, 500)
    if tipo not in TIPOS_PUBLICACION:
        raise HTTPException(status_code=422, detail="El tipo de publicación no es válido")
    if not sesion or not acuerdo or cuerpo.fecha is None or len(sesion) > 120 or len(acuerdo) > 120:
        raise HTTPException(status_code=422, detail="La sesión, el acuerdo y la fecha de esta publicación son obligatorios")
    if tipo in {"reasignacion", "correccion"} and not motivo_acta:
        raise HTTPException(status_code=422, detail="Esta publicación lleva el motivo del acuerdo")
    resoluciones = {
        item.solicitud_id: item
        for item in db.scalars(select(ResolucionComite).where(
            ResolucionComite.solicitud_id.in_(vistos), ResolucionComite.vigente.is_(True))).all()
    } if vistos else {}
    nombre = NOMBRES_PROGRAMA[programa]
    if tipo != "primera" and not resoluciones:
        raise HTTPException(status_code=409, detail="La primera publicación es la de la sesión inicial")
    if tipo == "reasignacion" and programa in {"RHF", "MFS"} and not cuerpo.audiencia:
        raise HTTPException(status_code=409, detail="Esta reasignación requiere que conste la garantía de audiencia")
    preparados = []
    cambios = 0
    nuevas = 0
    for renglon in cuerpo.renglones:
        fila = filas[renglon.solicitud_id]
        if fila.convocatoria_id != convocatoria_id or (fila.programa or "").upper() != programa:
            raise HTTPException(status_code=422, detail="Hay una solicitud que no es de esta convocatoria")
        if fila.estado not in ESTADOS_LISTA:
            raise HTTPException(status_code=422, detail="Hay una solicitud que todavía no entra a la lista")
        resultado = CORTES[renglon.corte]
        if resultado not in resultados_permitidos(fila.dictamen_juridico, fila.dictamen_tecnico):
            raise HTTPException(status_code=409, detail="Los dictámenes no permiten publicar esa solicitud en ese lugar")
        superficie = _numero_lista(renglon.superficie)
        dictamen = (fila.validacion_superficie or {}).get("dictamen_superficie") or {}
        tope = numero_superficie(dictamen.get("superficie_factible"))
        if tope is None and fila.superficie_ha is not None:
            tope = numero_superficie(fila.superficie_ha)
        if superficie is not None and tope is not None and superficie > tope:
            raise HTTPException(status_code=422, detail="La superficie publicada no puede subir del dictamen")
        previa = resoluciones.get(fila.id)
        _validar_lugar(tipo, fila, previa, resultado)
        if previa is None:
            nuevas += 1
        elif previa.resultado != resultado:
            cambios += 1
        motivo_lista = _texto_corto(renglon.motivo, 500)
        aviso = _aviso_publicacion(tipo, nombre, resultado, acuerdo, motivo_acta, motivo_lista, programa)
        preparados.append((fila, renglon, resultado, aviso, previa))
    if tipo == "primera" and (cambios or any(item[4] is not None for item in preparados)):
        raise HTTPException(status_code=409, detail="Ya hay una lista publicada. Otra lista se publica con otra sesión")
    if tipo != "primera" and any(item[4] is not None and item[4].acuerdo == acuerdo for item in preparados):
        raise HTTPException(status_code=409, detail="El acuerdo tiene que ser distinto del que ya se publicó")
    if tipo != "primera" and cambios == 0 and nuevas == 0:
        raise HTTPException(status_code=409, detail="Esta lista no cambia el lugar de ninguna solicitud")
    if tipo == "reasignacion" and not any(
        previa is not None and {previa.resultado, resultado} == {"aprobada", "lista_espera"}
        for _fila, _renglon, resultado, _aviso, previa in preparados
    ):
        raise HTTPException(status_code=409, detail="La reasignación mueve entre personas beneficiarias y la lista de espera")
    creados = []
    try:
        for fila, _renglon, resultado, aviso, previa in preparados:
            if previa is not None and previa.resultado == resultado:
                continue
            if previa is not None:
                previa.vigente = False
                db.flush()
            contenido = pdf_de_lineas([
                (16, "PROBOSQUE"),
                (13, TITULOS_PUBLICACION[tipo]),
                (12, f"Folio: {fila.folio or 'Sin folio'}"),
                (12, f"Programa: {nombre}"),
                (12, f"Convocatoria: {convocatoria_id}"),
                (12, f"Sesión {sesion}. Acuerdo {acuerdo}."),
                (12, aviso),
            ])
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
            db.add(ResolucionComite(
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
            ))
            if fila.estado in {"recibida", "dictaminada_juridico", "dictaminada_tecnico"}:
                fila.estado = "resuelta"
            marcar(fila, quien)
        anotar_lista_publicada(
            db,
            programa,
            [(fila.id, renglon.monto) for fila, renglon, resultado, _aviso, _previa in preparados if resultado == "aprobada"],
            sesion,
            acuerdo,
            cuerpo.fecha,
            quien["id"],
        )
        beneficiarios = [_renglon_publico(fila, renglon) for fila, renglon, resultado, _aviso, _previa in preparados if resultado == "aprobada"]
        espera = [_renglon_publico(fila, renglon) for fila, renglon, resultado, _aviso, _previa in preparados if resultado == "lista_espera"]
        no_factibles = [_renglon_publico(fila, renglon) for fila, renglon, resultado, _aviso, _previa in preparados if resultado == "no_aprobada"]
        pdf = _pdf_publicacion(convocatoria_id, programa, beneficiarios, espera, no_factibles, [
            TITULOS_PUBLICACION[tipo],
            f"Sesión {sesion}. Acuerdo {acuerdo}. {cuerpo.fecha.isoformat()}",
        ])
        db.commit()
    except HTTPException:
        db.rollback()
        for ruta in creados:
            ruta.unlink(missing_ok=True)
        raise
    except IntegrityError as exc:
        db.rollback()
        for ruta in creados:
            ruta.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="Una solicitud ya tiene resolución") from exc
    except Exception:
        db.rollback()
        for ruta in creados:
            ruta.unlink(missing_ok=True)
        raise
    return {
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


@router.post("/solicitudes/{solicitud_id}/resolucion", status_code=201)
def resolver(solicitud_id: int, resultado: str = Form(...), numero_sesion: str = Form(...),
             acuerdo: str = Form(...), fecha_resolucion: date = Form(...), motivo: str = Form(...),
             observaciones: str = Form(""), archivo: UploadFile = File(...),
             db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    fila = db.scalar(select(Solicitud).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if db.scalar(select(ResolucionComite.id).where(ResolucionComite.solicitud_id == solicitud_id, ResolucionComite.vigente.is_(True))):
        raise HTTPException(status_code=409, detail="La solicitud ya tiene una resolución")
    if resultado not in RESULTADOS:
        raise HTTPException(status_code=422, detail="Resultado inválido")
    if resultado not in resultados_permitidos(fila.dictamen_juridico, fila.dictamen_tecnico):
        raise HTTPException(status_code=409, detail="Los dictámenes no permiten esta resolución")
    if not numero_sesion.strip() or not acuerdo.strip() or not motivo.strip() or len(numero_sesion.strip()) > 120 or len(acuerdo.strip()) > 120:
        raise HTTPException(status_code=422, detail="Completa los campos obligatorios")
    contenido = archivo.file.read(20 * 1024 * 1024 + 1)
    if len(contenido) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo pasa de 20 MB")
    if not (archivo.filename or "").lower().endswith(".pdf") or not contenido.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    from uuid import uuid4
    nombre = f"{uuid4().hex}.pdf"
    ruta = carpeta_solicitud(solicitud_id) / nombre
    try:
        ruta.write_bytes(contenido)
        doc = DocumentoSolicitud(solicitud_id=solicitud_id, clase="acuerdo_comite", nombre=(archivo.filename or "acuerdo.pdf")[:240], titulo="Acuerdo del Comité", subido_por=quien["id"], ruta=nombre)
        db.add(doc)
        db.flush()
        resolucion = ResolucionComite(solicitud_id=solicitud_id, documento_id=doc.id, vigente=True, resultado=resultado,
                                     sesion=numero_sesion.strip(), acuerdo=acuerdo.strip(), fecha_resolucion=fecha_resolucion,
                                     motivo=motivo.strip(), observaciones=observaciones.strip(), usuario_id=quien["id"])
        db.add(resolucion)
        fila.estado = "resuelta"
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos"])
        uniformar_nombres(fila)
        respuesta = datos_resolucion(resolucion)
        db.commit()
        return respuesta
    except IntegrityError as exc:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="La solicitud ya tiene una resolución") from exc
    except Exception:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise
