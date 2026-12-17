"""Elegibilidad para lista y validación del lote antes de reemplazar resoluciones vigentes."""

from dataclasses import dataclass
from decimal import Decimal

from app.general.comite import Comite
from app.general.dictamen import Ausente, Conflicto

RESULTADOS = {"aprobada", "lista_espera", "no_aprobada"}
ESTADOS_LISTA = {"recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}


CORTES = {"beneficiario": "aprobada", "espera": "lista_espera", "no_factible": "no_aprobada"}
TIPOS_PUBLICACION = {"primera", "asignacion_posterior", "reasignacion", "correccion"}
ESTADOS_DESPUES = {"formalizada", "seguimiento", "cerrada", "archivada"}
AVISO = {
    "aprobada": "incluye esta solicitud como persona beneficiaria",
    "lista_espera": "deja esta solicitud en espera",
    "no_aprobada": "no aprueba esta solicitud",
}


@dataclass(frozen=True)
class Par:
    referencia: int
    estado: str
    juridico: str
    tecnico: str


@dataclass(frozen=True)
class Asignacion:
    dictamenes: Par
    capturada: bool
    superficie: Decimal | None
    tope: Decimal | None


@dataclass(frozen=True)
class Resolucion:
    dictamenes: Par
    resultado: str
    sesion: str
    acuerdo: str
    motivada: bool


@dataclass(frozen=True)
class Renglon:
    dictamenes: Par
    corte: str
    existe: bool
    convocatoria_id: int | None
    programa: str
    superficie: Decimal | None
    tope: Decimal | None
    previa: str | None
    acuerdo_previo: str | None
    motivo: str


@dataclass(frozen=True)
class Publicacion:
    convocatoria_id: int
    programa: str
    nombre: str
    tipo: str
    sesion: str
    acuerdo: str
    fecha: str | None
    motivo: str
    audiencia: bool
    renglones: list[Renglon]


def resultados_permitidos(juridico: str, tecnico: str) -> set[str]:
    if juridico == "no_procedente":
        return {"no_aprobada"}
    if juridico != "procedente":
        return set()
    if tecnico == "no_factible":
        return {"no_aprobada"}
    return RESULTADOS.copy() if tecnico == "factible" else set()


def situacion(par: Par) -> dict:
    listos = bool(resultados_permitidos(par.juridico.strip(), par.tecnico.strip()))
    return {
        "referencia": par.referencia, "listos": listos,
        "en_lista": par.estado in ESTADOS_LISTA and listos,
        "permitidos": sorted(resultados_permitidos(par.juridico, par.tecnico)),
    }


def asignar(fila: Asignacion) -> dict:
    if not situacion(fila.dictamenes)["en_lista"]:
        raise Ausente("La solicitud no está en la lista del ejercicio")
    if fila.capturada and (fila.superficie is None or fila.superficie < 0):
        raise ValueError("La superficie asignada no es un número")
    if fila.tope is not None and fila.superficie is not None and fila.superficie > fila.tope:
        raise ValueError("La superficie asignada no puede subir del dictamen")
    return {"referencia": fila.dictamenes.referencia, "asignada": str(fila.superficie) if fila.superficie is not None else None}


def resolver(fila: Resolucion) -> dict:
    if fila.resultado not in RESULTADOS:
        raise ValueError("Resultado inválido")
    par = fila.dictamenes
    if fila.resultado not in resultados_permitidos(par.juridico, par.tecnico):
        raise Conflicto("Los dictámenes no permiten esta resolución")
    sesion, acuerdo = fila.sesion.strip(), fila.acuerdo.strip()
    if not sesion or not acuerdo or not fila.motivada or len(sesion) > 120 or len(acuerdo) > 120:
        raise ValueError("Completa los campos obligatorios")
    return {"referencia": par.referencia, "resultado": fila.resultado, "sesion": sesion, "acuerdo": acuerdo}


def _validar_lugar(tipo: str, estado: str, previa: str | None, resultado: str) -> None:
    if previa is not None and previa != resultado and estado in ESTADOS_DESPUES:
        raise Conflicto("Esta solicitud ya avanzó después de la publicación y esta lista no cambia su lugar")
    if previa is None:
        if tipo in {"reasignacion", "correccion"}:
            raise Conflicto("Esta solicitud no estaba en la lista publicada")
        return
    if previa == resultado:
        return
    if tipo == "primera":
        raise Conflicto("Ya hay una lista publicada. Otra lista se publica con otra sesión")
    if tipo == "reasignacion":
        if {previa, resultado} != {"aprobada", "lista_espera"}:
            raise Conflicto("La reasignación solo mueve entre personas beneficiarias y la lista de espera")
        return
    if tipo == "asignacion_posterior":
        if previa == "lista_espera" and resultado == "aprobada":
            return
        raise Conflicto("Ese cambio de lugar se publica como reasignación o como corrección")
    if tipo != "correccion":
        raise ValueError("El tipo de publicación no es válido")


def _aviso_publicacion(tipo: str, nombre: str, resultado: str, acuerdo: str, motivo_acta: str, motivo_lista: str, comite: Comite) -> str:
    lugar = AVISO[resultado]
    if tipo == "primera":
        aviso = f"La lista publicada de {nombre} {lugar}."
    elif tipo == "asignacion_posterior":
        aviso = f"La asignación posterior del acuerdo {acuerdo}, de {nombre}, {lugar}."
    elif tipo == "reasignacion":
        aviso = f"La reasignación del acuerdo {acuerdo}, de {nombre}, {lugar}."
        if resultado == "aprobada":
            aviso = f"{aviso} La firma tiene como límite el último día hábil de septiembre de 2026."
        aviso += comite.nota_reasignacion
    else:
        aviso = f"La corrección del acuerdo {acuerdo}, de {nombre}, {lugar}."
    if motivo_acta and tipo != "primera":
        aviso = f"{aviso} {motivo_acta}"
    if motivo_lista and resultado != "aprobada":
        aviso = f"{aviso} {motivo_lista}"
    return aviso



def publicar(cuerpo: Publicacion, comite: Comite) -> list[dict]:
    vistos = set()
    for fila in cuerpo.renglones:
        if fila.dictamenes.referencia in vistos:
            raise ValueError("La lista repite una solicitud")
        vistos.add(fila.dictamenes.referencia)
        if fila.corte not in CORTES:
            raise ValueError("El resultado de la lista no es válido")
    if any(not fila.existe for fila in cuerpo.renglones):
        raise Ausente("Una solicitud de la lista no existe")
    tipo, sesion, acuerdo = cuerpo.tipo.strip(), cuerpo.sesion.strip(), cuerpo.acuerdo.strip()
    motivo_acta = cuerpo.motivo
    if tipo not in TIPOS_PUBLICACION:
        raise ValueError("El tipo de publicación no es válido")
    if not sesion or not acuerdo or cuerpo.fecha is None or len(sesion) > 120 or len(acuerdo) > 120:
        raise ValueError("La sesión, el acuerdo y la fecha de esta publicación son obligatorios")
    if tipo in {"reasignacion", "correccion"} and not motivo_acta:
        raise ValueError("Esta publicación lleva el motivo del acuerdo")
    publicadas = [fila for fila in cuerpo.renglones if fila.previa is not None]
    if tipo != "primera" and not publicadas:
        raise Conflicto("La primera publicación es la de la sesión inicial")
    if tipo == "reasignacion" and comite.audiencia and not cuerpo.audiencia:
        raise Conflicto("Esta reasignación requiere que conste la garantía de audiencia")
    decisiones = []
    cambios = nuevas = 0
    for fila in cuerpo.renglones:
        if fila.convocatoria_id != cuerpo.convocatoria_id or fila.programa.upper() != cuerpo.programa:
            raise ValueError("Hay una solicitud que no es de esta convocatoria")
        par = fila.dictamenes
        if par.estado not in ESTADOS_LISTA:
            raise ValueError("Hay una solicitud que todavía no entra a la lista")
        resultado = CORTES[fila.corte]
        if resultado not in resultados_permitidos(par.juridico, par.tecnico):
            raise Conflicto("Los dictámenes no permiten publicar esa solicitud en ese lugar")
        if fila.superficie is not None and fila.tope is not None and fila.superficie > fila.tope:
            raise ValueError("La superficie publicada no puede subir del dictamen")
        _validar_lugar(tipo, par.estado, fila.previa, resultado)
        if fila.previa is None:
            nuevas += 1
        elif fila.previa != resultado:
            cambios += 1
        aviso = _aviso_publicacion(tipo, cuerpo.nombre, resultado, acuerdo, motivo_acta, fila.motivo, comite)
        decisiones.append({"referencia": par.referencia, "resultado": resultado, "aviso": aviso})
    if tipo == "primera" and publicadas:
        raise Conflicto("Ya hay una lista publicada. Otra lista se publica con otra sesión")
    if tipo != "primera" and any(f.acuerdo_previo == acuerdo for f in publicadas):
        raise Conflicto("El acuerdo tiene que ser distinto del que ya se publicó")
    if tipo != "primera" and cambios == 0 and nuevas == 0:
        raise Conflicto("Esta lista no cambia el lugar de ninguna solicitud")
    if tipo == "reasignacion" and not cambios:
        raise Conflicto("La reasignación mueve entre personas beneficiarias y la lista de espera")
    return decisiones
