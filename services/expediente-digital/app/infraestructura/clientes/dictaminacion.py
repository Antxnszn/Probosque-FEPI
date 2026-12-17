"""Evaluación de actos por el servicio propietario antes de persistir el expediente."""

from app.infraestructura.configuracion import settings
from app.contratos.comite import AcuseEntrada, PublicarListasEntrada
from app.contratos.dictaminacion import (
    ActaResolucion,
    Asignada,
    Asistencia,
    DecisionLista,
    Juridico,
    PublicacionConfirmada,
    Resuelta,
    Situacion,
    Tecnico,
)
from app.contratos.parametros import LecturaParametros
from app.general.superficie import numero_superficie
from app.infraestructura.clientes.http import evaluar, verificar_referencias
from app.programas.visita import visita_de
from app.general.superficie_solicitud import resumen_superficie
from fastapi import HTTPException
from pydantic import TypeAdapter

JURIDICO = TypeAdapter(Juridico)
TECNICO = TypeAdapter(Tecnico)
SITUACIONES = TypeAdapter(list[Situacion])
ASIGNADA = TypeAdapter(Asignada)
RESUELTA = TypeAdapter(Resuelta)
ASISTENCIA = TypeAdapter(Asistencia)
LISTA = TypeAdapter(list[DecisionLista])
ACTA_RESOLUCION = TypeAdapter(ActaResolucion)
PUBLICACION_RESOLUCION = TypeAdapter(PublicacionConfirmada)


def _numero(valor) -> str | None:
    numero = numero_superficie(valor)
    return str(numero) if numero is not None else None


def numero_lista(texto: str | None) -> str | None:
    return _numero(str(texto or "").strip().replace(",", "."))


def _tope(fila) -> str | None:
    actual = (fila.validacion_superficie or {}).get("dictamen_superficie") or {}
    tope = _numero(actual.get("superficie_factible"))
    return tope if tope is not None else _numero(fila.superficie_ha)


def juridico(fila, procede: str) -> Juridico:
    datos = {"programa": fila.programa, "estado": fila.estado, "procede": procede}
    decision = evaluar(settings.dictaminacion_url, "/juridico", datos, JURIDICO)
    if decision.marca != procede.strip().lower():
        raise HTTPException(502, "El dictamen jurídico no corresponde a la revisión")
    return decision


def tecnico(
    fila,
    *,
    marca: str,
    superficie_factible: str,
    justificacion: str,
    puntuacion: str,
    conceptos: str,
    arbolada: str,
    anp: str,
    aprovechamiento: str,
    sobreposicion: str,
) -> Tecnico:
    comparacion = resumen_superficie(fila)
    datos = {
        "programa": fila.programa,
        "estado": fila.estado,
        "juridico": fila.dictamen_juridico or "",
        "marca": marca,
        "superficie": _numero(superficie_factible),
        "capturada": bool(superficie_factible.strip()),
        "declarada": comparacion["declarada"],
        "comprobada": comparacion["comprobada"],
        "justificada": bool(justificacion.strip()),
        "puntuacion": puntuacion,
        "conceptos": conceptos,
        "arbolada": _numero(arbolada),
        "arbolada_capturada": bool(arbolada.strip()),
        "anp_federal": anp,
        "aprovechamiento_permitido": aprovechamiento,
        "sobreposicion": sobreposicion,
    }
    decision = evaluar(settings.dictaminacion_url, "/tecnico", datos, TECNICO)
    if decision.marca != marca.strip().lower() or decision.superficie != datos["superficie"]:
        raise HTTPException(502, "El dictamen técnico no corresponde a los datos de campo")
    return decision


def par(fila) -> dict:
    return {
        "referencia": fila.id,
        "estado": fila.estado,
        "juridico": fila.dictamen_juridico or "",
        "tecnico": fila.dictamen_tecnico or "",
    }


def _consultar(pares: list[dict]) -> dict[int, Situacion]:
    if not pares:
        return {}
    decisiones = evaluar(settings.dictaminacion_url, "/situaciones", pares, SITUACIONES)
    verificar_referencias([p.referencia for p in decisiones], [d["referencia"] for d in pares])
    return {p.referencia: p for p in decisiones}


def situaciones(filas) -> dict[int, Situacion]:
    return _consultar([par(fila) for fila in filas])


def resultados_permitidos(juridico: str, tecnico: str) -> set[str]:
    # Regla general de compatibilidad entre dos dictámenes, independiente del expediente.
    pares = [{"referencia": 0, "estado": "", "juridico": juridico or "", "tecnico": tecnico or ""}]
    return set(_consultar(pares)[0].permitidos)


def asignar(fila, superficie: str) -> str | None:
    texto = (superficie or "").strip()
    datos = {
        "dictamenes": par(fila),
        "capturada": bool(texto),
        "superficie": numero_lista(texto),
        "tope": _tope(fila),
    }
    respuesta = evaluar(settings.dictaminacion_url, "/asignacion", datos, ASIGNADA)
    verificar_referencias([respuesta.referencia], [fila.id])
    if respuesta.asignada != datos["superficie"]:
        raise HTTPException(502, "La superficie devuelta no corresponde a la asignada")
    return respuesta.asignada


def asistencia(cuerpo: AcuseEntrada) -> Asistencia:
    datos = cuerpo.model_dump(mode="json")
    datos["programa"] = cuerpo.programa.strip().upper()
    return evaluar(settings.dictaminacion_url, "/sesion", datos, ASISTENCIA)


def resolver(fila, resultado, sesion, acuerdo, motivo) -> Resuelta:
    datos = {
        "dictamenes": par(fila),
        "resultado": resultado,
        "sesion": sesion,
        "acuerdo": acuerdo,
        "motivada": bool(motivo.strip()),
    }
    decision = evaluar(settings.dictaminacion_url, "/resolucion", datos, RESUELTA)
    verificar_referencias([decision.referencia], [fila.id])
    if (decision.resultado, decision.sesion, decision.acuerdo) != (
        resultado,
        sesion.strip(),
        acuerdo.strip(),
    ):
        raise HTTPException(502, "La resolución no corresponde al acuerdo solicitado")
    return decision


def _datos_publicacion(
    convocatoria_id: int,
    programa: str,
    nombre: str,
    cuerpo: PublicarListasEntrada,
    filas: dict,
    previas: dict,
    motivo: str,
    motivos: list[str],
) -> dict:
    registros = []
    for renglon, nota in zip(cuerpo.renglones, motivos, strict=True):
        fila = filas.get(renglon.solicitud_id)
        previa = previas.get(renglon.solicitud_id)
        registros.append(
            {
                "dictamenes": par(fila)
                if fila
                else {"referencia": renglon.solicitud_id, "estado": "", "juridico": "", "tecnico": ""},
                "existe": fila is not None,
                "corte": renglon.corte,
                "convocatoria_id": fila.convocatoria_id if fila else None,
                "programa": (fila.programa or "") if fila else "",
                "superficie": numero_lista(renglon.superficie),
                "tope": _tope(fila) if fila else None,
                "previa": previa.resultado if previa else None,
                "acuerdo_previo": previa.acuerdo if previa else None,
                "motivo": nota,
            }
        )
    return {
        "convocatoria_id": convocatoria_id,
        "programa": programa,
        "nombre": nombre,
        "tipo": cuerpo.tipo,
        "sesion": cuerpo.sesion,
        "acuerdo": cuerpo.acuerdo,
        "fecha": cuerpo.fecha.isoformat() if cuerpo.fecha else None,
        "motivo": motivo,
        "audiencia": cuerpo.audiencia,
        "renglones": registros,
    }


def publicar(
    convocatoria_id: int,
    programa: str,
    nombre: str,
    cuerpo: PublicarListasEntrada,
    filas: dict,
    previas: dict,
    motivo: str,
    motivos: list[str],
) -> list[DecisionLista]:
    datos = _datos_publicacion(convocatoria_id, programa, nombre, cuerpo, filas, previas, motivo, motivos)
    decisiones = evaluar(settings.dictaminacion_url, "/publicacion", datos, LISTA)
    verificar_referencias([p.referencia for p in decisiones], [r.solicitud_id for r in cuerpo.renglones])
    return decisiones


PARAMETROS = TypeAdapter(LecturaParametros)


def parametros(fila, medicion: dict[str, str]) -> LecturaParametros:
    datos = visita_de(fila.programa).para_parametros(fila, medicion)
    resultado = evaluar(settings.dictaminacion_url, "/parametros", datos, PARAMETROS)
    verificar_referencias([resultado.referencia], [fila.id])
    if resultado.programa != fila.programa:
        raise HTTPException(502, "Los parámetros no corresponden al programa del expediente")
    return resultado


def _cabecera_operacion(operacion_id: str) -> dict[str, str]:
    return {"X-Operacion-ID": operacion_id} if operacion_id else {}


def resolver_acto(
    *,
    contexto: dict,
    observaciones: str,
    emisor: str,
    version: int,
    operacion_id: str,
) -> ActaResolucion:
    """Persiste la resolución en su propietario y devuelve el acto confirmado."""
    datos = {
        "contexto": contexto,
        "observaciones": observaciones,
        "emisor": emisor,
        "version": version,
    }
    acto = evaluar(
        settings.dictaminacion_url, "/resoluciones-comite", datos, ACTA_RESOLUCION,
        _cabecera_operacion(operacion_id),
    )
    if acto.solicitud_id != contexto.get("solicitud_id"):
        raise HTTPException(502, "La resolución no corresponde a la solicitud")
    return acto


def publicar_actos(
    convocatoria_id: int,
    programa: str,
    nombre: str,
    cuerpo: PublicarListasEntrada,
    filas: dict,
    previas: dict,
    motivo: str,
    motivos: list[str],
    *,
    operacion_id: str,
) -> PublicacionConfirmada:
    """Registra el lote de resoluciones de una publicación en su propietario."""
    datos = _datos_publicacion(convocatoria_id, programa, nombre, cuerpo, filas, previas, motivo, motivos)
    publicacion = evaluar(
        settings.dictaminacion_url, "/resoluciones-comite/publicacion", datos,
        PUBLICACION_RESOLUCION, _cabecera_operacion(operacion_id),
    )
    referencias = [fila["dictamenes"]["referencia"] for fila in datos["renglones"]]
    verificar_referencias([acto.solicitud_id for acto in publicacion.actos], referencias)
    return publicacion
