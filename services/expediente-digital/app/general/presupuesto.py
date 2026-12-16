"""Cálculo del libro por orden de fecha e identificador. Todos los importes son pesos."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Protocol

from app.general.errores import Conflicto, DatoInvalido
from app.programas.presupuesto import PARTIDAS_2026, partida_de

TIPOS = {"bolsa_asignada", "aportacion", "reintegro", "adecuacion"}
ORIGENES = {"federacion": "Federación", "estado": "Estado", "municipio": "Municipio", "particular": "Particular"}
SUMAN = {"aportacion", "reintegro"}
RESTAN = {"adecuacion", "lista_publicada"}
TEXTO_INICIO = "Suma de las listas de personas beneficiarias publicadas en 2026."


class Movimiento(Protocol):
    id: int
    programa: str
    tipo: str
    monto: int
    fecha: date
    sesion: str
    acuerdo: str
    motivo: str
    origen: str


@dataclass
class Saldo:
    base: int
    ajuste: int = 0
    publicado: int = 0
    asignada: bool = False

    @property
    def techo(self) -> int:
        return self.base + self.ajuste

    @property
    def disponible(self) -> int:
        return self.techo - self.publicado

    def incorporar(self, mov: Movimiento) -> None:
        if mov.tipo == "bolsa_asignada":
            self.base = mov.monto
            self.asignada = True
        elif mov.tipo in SUMAN:
            self.ajuste += mov.monto
        elif mov.tipo == "adecuacion":
            self.ajuste -= mov.monto
        elif mov.tipo == "lista_publicada":
            self.publicado += mov.monto


def programa_valido(texto: str) -> str:
    programa = (texto or "").strip().upper()
    partida_de(programa)
    return programa


def pesos_enteros(valor) -> int:
    texto = str(valor if valor is not None else "").strip().replace("$", "").replace(",", "").replace(" ", "")
    if not texto or texto.startswith("-"):
        raise DatoInvalido("El monto se anota en pesos, mayor que cero")
    try:
        numero = Decimal(texto)
    except InvalidOperation as exc:
        raise DatoInvalido("El monto se anota en pesos, mayor que cero") from exc
    if not numero.is_finite() or numero != numero.to_integral_value() or numero <= 0 or numero > 2_000_000_000:
        raise DatoInvalido("El monto se anota en pesos enteros, mayor que cero")
    return int(numero)


def _pesos_lista(texto: str | None) -> int:
    limpio = str(texto or "").strip().replace("$", "").replace(",", "").replace(" ", "")
    if not limpio:
        return 0
    try:
        numero = Decimal(limpio)
    except InvalidOperation:
        return 0
    if not numero.is_finite():
        raise DatoInvalido("El monto de la lista debe ser un número finito")
    if numero <= 0:
        return 0
    try:
        return int(numero.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except InvalidOperation as exc:
        raise DatoInvalido("El monto de la lista no se puede representar en pesos") from exc


def _texto(valor: str, limite: int) -> str:
    texto = " ".join((valor or "").split())
    if len(texto) > limite:
        raise DatoInvalido("El texto pasa del límite")
    return texto


def _origen(mov: Movimiento) -> str:
    if mov.tipo == "lista_publicada":
        return f"Sesión {mov.sesion}. Acuerdo {mov.acuerdo}. La resta la deja la publicación."
    if mov.tipo == "reintegro":
        return f"Acuerdo {mov.acuerdo}. {mov.motivo}".strip()
    if mov.tipo == "aportacion":
        quien = ORIGENES.get(mov.origen, mov.origen)
        return f"{quien}. {mov.motivo}".strip()
    return mov.motivo


def _signo(tipo: str) -> str:
    if tipo in SUMAN or tipo == "inicio":
        return "+"
    if tipo in RESTAN:
        return "−"
    return ""


def _nombre(tipo: str) -> str:
    return {
        "inicio": "Inicio",
        "bolsa_asignada": "Bolsa asignada",
        "aportacion": "Aportación",
        "reintegro": "Reintegro",
        "adecuacion": "Adecuación",
        "lista_publicada": "Lista publicada",
    }[tipo]


def _consolidar(movimientos: list[Movimiento], programa: str | None = None) -> tuple[list[dict], list[dict]]:
    """Un mismo cálculo para la consulta de Finanzas y la propuesta sin historial."""
    saldos = {clave: Saldo(partida.inicial) for clave, partida in PARTIDAS_2026.items()}
    filas = []
    for mov in movimientos:
        if mov.programa not in saldos:
            # Un movimiento histórico sin partida conocida no se carga a otra bolsa.
            continue
        saldo = saldos[mov.programa]
        saldo.incorporar(mov)
        if mov.programa != programa:
            continue
        filas.append({
            "id": mov.id,
            "fecha": mov.fecha.isoformat(),
            "tipo": mov.tipo,
            "nombre": _nombre(mov.tipo),
            "origen": _origen(mov),
            "monto": mov.monto,
            "signo": _signo(mov.tipo),
            "queda": max(0, saldo.disponible),
        })
    programas = []
    for clave, saldo in saldos.items():
        partida = partida_de(clave)
        programas.append({
            "programa": clave,
            "nombre": partida.nombre,
            "corto": partida.corto,
            "techo": max(0, saldo.techo),
            "queda": max(0, saldo.disponible),
            "bolsa_registrada": saldo.asignada,
            "recurso": partida.recurso,
            "nota": partida.nota(saldo.asignada),
        })
    return programas, filas


def disponibilidad(movimientos: list[Movimiento]) -> dict[str, int]:
    programas, _ = _consolidar(movimientos)
    return {fila["programa"]: fila["queda"] for fila in programas}


def resumen(programa: str, movimientos: list[Movimiento]) -> dict:
    base = partida_de(programa).inicial
    filas = [{
        "id": 0,
        "fecha": "2026-01-27",
        "tipo": "inicio",
        "nombre": "Inicio",
        "origen": TEXTO_INICIO,
        "monto": base,
        "signo": "+",
        "queda": base,
    }]
    programas, movimientos_visibles = _consolidar(movimientos, programa)
    filas.extend(movimientos_visibles)
    elegido = next(item for item in programas if item["programa"] == programa)
    return {
        "programa": programa,
        "nombre": elegido["nombre"],
        "techo": elegido["techo"],
        "queda": elegido["queda"],
        "bolsa_registrada": elegido["bolsa_registrada"],
        "recurso": elegido["recurso"],
        "nota": elegido["nota"],
        "programas": programas,
        "movimientos": filas,
    }


def incremento_lista(
    anteriores: dict[str, int], beneficiarios: list[tuple[int, str | None]],
) -> tuple[int, dict[str, int]]:
    """Conservar la marca máxima previa por solicitud, sin inferir liberaciones."""
    marca = dict(anteriores)
    delta = 0
    for solicitud_id, monto in beneficiarios:
        pesos = _pesos_lista(monto)
        previo = marca.get(str(solicitud_id), 0)
        if pesos > previo:
            delta += pesos - previo
            marca[str(solicitud_id)] = pesos
    return delta, marca


def validar_movimiento(tipo: str, monto: str, motivo: str, acuerdo: str, origen: str) -> dict:
    tipo = tipo.strip()
    if tipo not in TIPOS:
        raise DatoInvalido("El tipo de movimiento no es válido")
    pesos = pesos_enteros(monto)
    motivo = _texto(motivo, 500)
    if not motivo:
        raise DatoInvalido("El motivo es obligatorio")
    if tipo == "reintegro":
        acuerdo = _texto(acuerdo, 120)
        if not acuerdo:
            raise DatoInvalido("El reintegro lleva el acuerdo del comité")
    else:
        acuerdo = ""
    if tipo == "aportacion":
        origen = (origen or "").strip().lower()
        if origen not in ORIGENES:
            raise DatoInvalido("La aportación dice de dónde llega el dinero")
    else:
        origen = ""
    return dict(tipo=tipo, monto=pesos, motivo=motivo, acuerdo=acuerdo, origen=origen)


def validar_saldo(programa: str, movimientos: list[Movimiento], tipo: str, monto: int) -> None:
    saldo = Saldo(partida_de(programa).inicial)
    for mov in movimientos:
        saldo.incorporar(mov)
    if tipo == "bolsa_asignada" and saldo.asignada:
        raise Conflicto("La bolsa del ejercicio ya está registrada. Un cambio posterior se anota como adecuación o como aportación")
    if tipo == "adecuacion" and monto > max(0, saldo.disponible):
        raise DatoInvalido("El recorte pasa de lo que queda")
