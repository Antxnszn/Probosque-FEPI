"""Traducción entre el agregado documental y los contratos de lectura de Métricas."""

from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, TypeAdapter

from app.infraestructura.configuracion import settings
from app.infraestructura.clientes.http import evaluar, verificar_referencias
from app.programas.postulacion import PROGRAMAS


class Indicador(BaseModel):
    nombre: str
    valor: str


class Cifras(BaseModel):
    referencia: int
    hectareas: str
    monto: str


class Tablero(BaseModel):
    programa: str
    beneficiario: int = Field(ge=0)
    lista_espera: int = Field(ge=0)
    fuera: int = Field(ge=0)
    disponibles: list[Indicador] = Field(min_length=1)
    padron: list[Cifras]


class Pase(BaseModel):
    referencia: int
    resultado: Literal["", "reintegro", "cierre"]


TABLEROS = TypeAdapter(list[Tablero])
PASES = TypeAdapter(list[Pase])
CAMPOS = {"lluvia", "infiltracion", "pendiente", "cuenca_alta", "plantas_vistas", "obras_suelo", "especies"}
INVENTARIO = {"especie", "diametro", "altura", "arboles_ha", "plantas"}


def _medicion(datos: dict) -> dict:
    valores = {k: v for k, v in datos.items() if k in CAMPOS}
    if isinstance(datos.get("inventario"), list):
        valores["inventario"] = [
            {k: v for k, v in pieza.items() if k in INVENTARIO}
            for pieza in datos["inventario"] if isinstance(pieza, dict)
        ]
    return valores


def _registro(referencia, fila):
    registro = fila.validacion_superficie or {}
    dictamen = registro.get("dictamen_superficie") or {}
    candidatas = (dictamen.get("superficie_factible"), registro.get("comprobada"), fila.superficie_ha if fila.wkt else None)
    visitas = sorted(fila.visitas or [], key=lambda visita: (visita.fecha, visita.id), reverse=True)
    return {
        "referencia": referencia,
        "programa": fila.programa,
        "resultado": fila.resolucion.resultado,
        "superficies": [str(v) if v is not None else None for v in candidatas],
        "avisados": [str(p.monto) for p in fila.pedidos if p.estado == "avisado"],
        "marcas": [k for k, v in (fila.datos_tecnicos or {}).items()
                   if k.startswith(("etf_", "fsc_")) and str(v).strip() == "si"],
        "inicial": _medicion((fila.informe_visita or {}).get("datos") or {}),
        "mediciones": [_medicion(v.medicion or {}) for v in visitas],
    }


def indicadores(filas) -> list[dict]:
    datos = [_registro(i, fila) for i, fila in enumerate(filas)
             if fila.resolucion is not None and fila.programa in PROGRAMAS]
    tableros = evaluar(settings.metricas_cierre_url, "/indicadores", datos, TABLEROS)
    if [tabla.programa for tabla in tableros] != list(PROGRAMAS):
        raise HTTPException(502, "El servicio devolvió un conjunto de programas inesperado")
    respuesta = []
    for tabla in tableros:
        esperadas = [d["referencia"] for d in datos if d["programa"] == tabla.programa and d["resultado"] == "aprobada"]
        verificar_referencias([p.referencia for p in tabla.padron], esperadas)
        if tabla.beneficiario != len(tabla.padron):
            raise HTTPException(502, "El número de beneficiarios y el padrón no coinciden")
        padron = []
        for cifras in tabla.padron:
            fila = filas[cifras.referencia]
            padron.append({
                "nombre": fila.nombre_solicitante, "folio": fila.folio or "", "predio": fila.nombre_predio or "",
                "municipio": fila.municipio or "", "hectareas": cifras.hectareas, "monto": cifras.monto,
            })
        respuesta.append({**tabla.model_dump(exclude={"padron"}), "padron": padron})
    return respuesta


def evaluar_cierres(datos: list[dict]) -> dict[int, str]:
    if not datos:
        return {}
    pases = evaluar(settings.metricas_cierre_url, "/cierres", datos, PASES)
    verificar_referencias([p.referencia for p in pases], [d["referencia"] for d in datos])
    return {p.referencia: p.resultado for p in pases}
