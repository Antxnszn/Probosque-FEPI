from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.modelos import MovimientoPresupuesto

router = APIRouter(prefix="/interno/v1/finanzas", tags=["presupuesto"])

PROGRAMAS = ("CC", "PSA", "RHF", "PS", "MFS")
INICIO = {"CC": 7_941_680, "PSA": 148_901_391, "RHF": 27_395_045, "PS": 3_743_600, "MFS": 4_058_600}
NOMBRES = {
    "CC": "Capturando Carbono",
    "PSA": "PSAHEM",
    "RHF": "Restauración Hidrológico-Forestal",
    "PS": "Plantaciones Sustentables",
    "MFS": "Manejo Forestal Sustentable",
}
CORTOS = {"CC": "Carbono", "PSA": "PSAHEM", "RHF": "Restauración", "PS": "Plantaciones", "MFS": "Manejo"}
TIPOS = {"bolsa_asignada", "aportacion", "reintegro", "adecuacion"}
RECURSO = {"CC": "ordinario", "PSA": "fideicomiso", "RHF": "ordinario", "PS": "ordinario", "MFS": "ordinario"}
ORIGENES = {"federacion": "Federación", "estado": "Estado", "municipio": "Municipio", "particular": "Particular"}
SUMAN = {"aportacion", "reintegro"}
RESTAN = {"adecuacion", "lista_publicada"}
TEXTO_INICIO = "Suma de las listas de personas beneficiarias publicadas en 2026."


class MovimientoEntrada(BaseModel):
    programa: str
    tipo: str
    monto: str
    fecha: date
    motivo: str = ""
    acuerdo: str = ""
    origen: str = ""


LECTORES = {"administracion_finanzas", "comite", "area_tecnica"}


def acceso(quien: dict) -> None:
    exige(quien, {"administracion_finanzas"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def acceso_lectura(quien: dict) -> None:
    exige(quien, LECTORES)
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def _programa(texto: str) -> str:
    programa = (texto or "").strip().upper()
    if programa not in INICIO:
        raise HTTPException(status_code=422, detail="El programa no es uno de los cinco")
    return programa


def pesos_enteros(valor) -> int:
    texto = str(valor if valor is not None else "").strip().replace("$", "").replace(",", "").replace(" ", "")
    if not texto or texto.startswith("-"):
        raise HTTPException(status_code=422, detail="El monto se anota en pesos, mayor que cero")
    try:
        numero = Decimal(texto)
    except InvalidOperation as exc:
        raise HTTPException(status_code=422, detail="El monto se anota en pesos, mayor que cero") from exc
    if numero != numero.to_integral_value() or numero <= 0 or numero > 2_000_000_000:
        raise HTTPException(status_code=422, detail="El monto se anota en pesos enteros, mayor que cero")
    return int(numero)


def _pesos_lista(texto: str | None) -> int:
    limpio = str(texto or "").strip().replace("$", "").replace(",", "").replace(" ", "")
    if not limpio:
        return 0
    try:
        numero = Decimal(limpio)
    except InvalidOperation:
        return 0
    if numero <= 0:
        return 0
    return int(numero.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _texto(valor: str, limite: int) -> str:
    texto = " ".join((valor or "").split())
    if len(texto) > limite:
        raise HTTPException(status_code=422, detail="El texto pasa del límite")
    return texto


def movimientos_de(db: Session, programa: str) -> list[MovimientoPresupuesto]:
    return list(db.scalars(select(MovimientoPresupuesto).where(MovimientoPresupuesto.programa == programa).order_by(MovimientoPresupuesto.fecha, MovimientoPresupuesto.id)).all())


def _partida(programa: str, movimientos: list[MovimientoPresupuesto]) -> tuple[int, int, int]:
    base = INICIO[programa]
    aportaciones = reintegros = adecuaciones = listas = 0
    for mov in movimientos:
        if mov.tipo == "bolsa_asignada":
            base = mov.monto
        elif mov.tipo == "aportacion":
            aportaciones += mov.monto
        elif mov.tipo == "reintegro":
            reintegros += mov.monto
        elif mov.tipo == "adecuacion":
            adecuaciones += mov.monto
        elif mov.tipo == "lista_publicada":
            listas += mov.monto
    techo = base + aportaciones + reintegros - adecuaciones
    saldo = techo - listas
    return techo, saldo, base


def _origen(mov: MovimientoPresupuesto) -> str:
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


def _filas(programa: str, movimientos: list[MovimientoPresupuesto]) -> list[dict]:
    base = INICIO[programa]
    aportaciones = reintegros = adecuaciones = listas = 0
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
    for mov in movimientos:
        if mov.tipo == "bolsa_asignada":
            base = mov.monto
        elif mov.tipo == "aportacion":
            aportaciones += mov.monto
        elif mov.tipo == "reintegro":
            reintegros += mov.monto
        elif mov.tipo == "adecuacion":
            adecuaciones += mov.monto
        elif mov.tipo == "lista_publicada":
            listas += mov.monto
        saldo = base + aportaciones + reintegros - adecuaciones - listas
        filas.append({
            "id": mov.id,
            "fecha": mov.fecha.isoformat(),
            "tipo": mov.tipo,
            "nombre": _nombre(mov.tipo),
            "origen": _origen(mov),
            "monto": mov.monto,
            "signo": _signo(mov.tipo),
            "queda": max(0, saldo),
        })
    return filas


def _nota(programa: str, bolsa: bool) -> str:
    if programa == "PSA":
        return "Fideicomiso FIPASAHEM. El reintegro queda en esa cuenta y no pasa a un presupuesto ordinario."
    base = "Bolsa asignada al ejercicio." if bolsa else "Suma de listas publicadas 2026."
    if programa == "PS":
        return f"{base} El concepto III es planta y asesoría y no entra a esta bolsa."
    if programa in {"RHF", "PS"}:
        return f"{base} La planta de vivero es recurso en especie y no entra a esta bolsa."
    return base


def lectura(db: Session, programa: str) -> dict:
    todos = list(db.scalars(select(MovimientoPresupuesto).order_by(MovimientoPresupuesto.fecha, MovimientoPresupuesto.id)).all())
    por_programa: dict[str, list[MovimientoPresupuesto]] = {clave: [] for clave in PROGRAMAS}
    for mov in todos:
        if mov.programa in por_programa:
            por_programa[mov.programa].append(mov)
    programas = []
    for clave in PROGRAMAS:
        filas = por_programa[clave]
        techo, saldo, _base = _partida(clave, filas)
        programas.append({
            "programa": clave,
            "nombre": NOMBRES[clave],
            "corto": CORTOS[clave],
            "techo": max(0, techo),
            "queda": max(0, saldo),
            "bolsa_registrada": any(item.tipo == "bolsa_asignada" for item in filas),
            "recurso": RECURSO[clave],
            "nota": _nota(clave, any(item.tipo == "bolsa_asignada" for item in filas)),
        })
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
        "movimientos": _filas(programa, por_programa[programa]),
    }


def anotar_lista_publicada(db: Session, programa: str, beneficiarios: list[tuple[int, str | None]], sesion: str, acuerdo: str, fecha: date, usuario_id: int) -> None:
    if programa not in INICIO:
        return
    ultimo = db.scalar(select(MovimientoPresupuesto).where(
        MovimientoPresupuesto.programa == programa,
        MovimientoPresupuesto.tipo == "lista_publicada",
    ).order_by(MovimientoPresupuesto.id.desc()))
    marca = {str(clave): int(valor) for clave, valor in ((ultimo.detalle or {}).get("solicitudes") or {}).items()} if ultimo else {}
    delta = 0
    for solicitud_id, monto in beneficiarios:
        pesos = _pesos_lista(monto)
        previo = marca.get(str(solicitud_id), 0)
        if pesos > previo:
            delta += pesos - previo
            marca[str(solicitud_id)] = pesos
    if delta <= 0:
        return
    db.add(MovimientoPresupuesto(
        programa=programa,
        tipo="lista_publicada",
        monto=delta,
        fecha=fecha,
        motivo="La resta la deja la publicación.",
        acuerdo=acuerdo[:120],
        sesion=sesion[:120],
        detalle={"solicitudes": marca},
        usuario_id=usuario_id,
    ))
    db.flush()


@router.get("/presupuesto")
def consultar(programa: str = "CC", db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_lectura(quien)
    return lectura(db, _programa(programa))


@router.post("/presupuesto", status_code=201)
def registrar(cuerpo: MovimientoEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    programa = _programa(cuerpo.programa)
    tipo = cuerpo.tipo.strip()
    if tipo not in TIPOS:
        raise HTTPException(status_code=422, detail="El tipo de movimiento no es válido")
    monto = pesos_enteros(cuerpo.monto)
    motivo = _texto(cuerpo.motivo, 500)
    if not motivo:
        raise HTTPException(status_code=422, detail="El motivo es obligatorio")
    acuerdo = ""
    origen = ""
    if tipo == "reintegro":
        acuerdo = _texto(cuerpo.acuerdo, 120)
        if not acuerdo:
            raise HTTPException(status_code=422, detail="El reintegro lleva el acuerdo del comité")
    if tipo == "aportacion":
        origen = (cuerpo.origen or "").strip().lower()
        if origen not in ORIGENES:
            raise HTTPException(status_code=422, detail="La aportación dice de dónde llega el dinero")
    filas = movimientos_de(db, programa)
    if tipo == "bolsa_asignada" and any(item.tipo == "bolsa_asignada" for item in filas):
        raise HTTPException(status_code=409, detail="La bolsa del ejercicio ya está registrada. Un cambio posterior se anota como adecuación o como aportación")
    if tipo == "adecuacion":
        _techo, saldo, _base = _partida(programa, filas)
        if monto > max(0, saldo):
            raise HTTPException(status_code=422, detail="El recorte pasa de lo que queda")
    db.add(MovimientoPresupuesto(
        programa=programa,
        tipo=tipo,
        monto=monto,
        fecha=cuerpo.fecha,
        motivo=motivo,
        acuerdo=acuerdo,
        origen=origen,
        usuario_id=quien["id"],
    ))
    db.commit()
    return lectura(db, programa)
