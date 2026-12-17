"""Recorrido sin escritura. No reserva saldo ni modifica el lugar ya publicado."""

from dataclasses import dataclass

from app.general.comite import Comite
from app.general.listas import situacion
from app.general.priorizacion import Candidatura, Lugar, Preferencia


@dataclass(frozen=True)
class Propuesta:
    saldos: dict[str, int]
    filas: list[Candidatura]


def _ordenar(filas: list[tuple[Candidatura, Lugar]], preferencia: Preferencia) -> None:
    ancho = max((len(l.claves) for _, l in filas), default=0)

    def clave(par: tuple[Candidatura, Lugar]):
        fila, lugar = par
        dia = fila.fecha[:10] if preferencia.por_dia else ""
        vector = lugar.claves + (0,) * (ancho - len(lugar.claves))
        return dia, tuple(-valor for valor in vector), fila.fecha, fila.dictamenes.referencia

    filas.sort(key=clave)


def _corte(fila: Candidatura, minimo: float | None, queda: float, cortado: bool) -> dict:
    ha, monto, detalle = fila.hectareas, fila.monto, fila.detalle
    sin_pago = ha is not None and (ha <= 0 or (minimo is not None and ha < minimo))
    if sin_pago:
        monto = 0
    if cortado:
        corte = "espera"
        motivo = SIN_SALDO
    elif sin_pago:
        corte = "espera"
        piso = "sin superficie asignada" if minimo is None else f"debajo del mínimo pagable de {minimo} ha"
        detalle += (
            f" Sigue factible. La superficie asignada queda {piso}, así que no recibe recurso y pasa a espera. "
            "Quienes van después conservan su lugar."
        )
        motivo = "Sigue factible y la superficie asignada no recibe recurso."
    elif monto is None:
        corte = "sin_cuota"
        motivo = "Sigue factible y no hay cuota publicada para calcular el monto."
    elif monto <= queda:
        corte, motivo = "beneficiario", ""
    else:
        corte, motivo = "espera", SIN_SALDO
    return {"corte": corte, "motivo_espera": motivo, "monto": monto, "detalle": detalle}


SIN_SALDO = "El monto ya no cabe en lo que queda. Desde este lugar, los siguientes también pasan a espera."


def recorrer(filas: list[Candidatura], saldo: int, preferencia: Preferencia, comite: Comite) -> dict:
    factibles, no_factibles, pendientes = [], [], []
    for fila in filas:
        par = fila.dictamenes
        evaluacion = situacion(par)
        if not evaluacion["en_lista"]:
            raise ValueError("La solicitud no está en la lista del ejercicio")
        if par.juridico == "no_procedente" or par.tecnico == "no_factible":
            motivo = (
                "Dictamen jurídico no procedente."
                if par.juridico == "no_procedente"
                else "Dictamen técnico no factible."
            )
            no_factibles.append({"referencia": par.referencia, "motivo": motivo})
        elif "aprobada" in evaluacion["permitidos"]:
            factibles.append((fila, preferencia.lugar(fila)))
        else:
            pendientes.append(par.referencia)

    _ordenar(factibles, preferencia)
    queda = saldo
    cortado = False
    ordenadas = []
    for fila, lugar in factibles:
        resultado = _corte(fila, preferencia.minimo, queda, cortado)
        if resultado["corte"] == "beneficiario":
            queda -= resultado["monto"]
        elif resultado["monto"] is not None and resultado["monto"] > queda:
            cortado = True
        ordenadas.append(
            {
                "referencia": fila.dictamenes.referencia,
                "motivo": "Procedente y factible.",
                "hectareas": fila.hectareas,
                "factores": lugar.texto,
                "puntaje": lugar.puntaje,
                "modalidad": fila.modalidad,
                **resultado,
            }
        )
    return {
        "ordenadas": ordenadas,
        "no_factibles": no_factibles,
        "pendientes": pendientes,
        "bolsa": saldo,
        "queda": queda,
        "comite": comite.integracion(),
    }


def proponer(peticion: Propuesta, preferencias: dict[str, Preferencia], comites: dict[str, Comite]) -> dict:
    if peticion.saldos.keys() != preferencias.keys() or any(s < 0 for s in peticion.saldos.values()):
        raise ValueError("Se necesita el saldo disponible de cada partida")
    grupos = {programa: [] for programa in peticion.saldos}
    vistas = set()
    for fila in peticion.filas:
        if fila.programa not in grupos:
            raise ValueError("El programa no es uno de los cinco")
        referencia = fila.dictamenes.referencia
        if referencia in vistas:
            raise ValueError("La referencia de expediente está repetida")
        vistas.add(referencia)
        grupos[fila.programa].append(fila)
    return {
        codigo: recorrer(filas, peticion.saldos[codigo], preferencias[codigo], comites[codigo])
        for codigo, filas in grupos.items()
    }
