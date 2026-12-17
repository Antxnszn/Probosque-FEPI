"""Proyecciones de pago y de seguimiento. Se excluyen las cuentas, archivos e identidades."""

from decimal import Decimal
from math import isfinite
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, TypeAdapter, model_validator

from app.infraestructura.configuracion import settings
from app.contratos.propuestas import Cotizacion
from app.general.periodo import es_incumplimiento
from app.general.superficie import hectareas, numero_superficie
from app.infraestructura.clientes.http import evaluar, verificar_referencias
from app.programas.periodo import es_navidad, paquete_listo

CANTIDADES = {
    "modalidad_uno", "modalidad_dos", "bosques_agua", "preservacion_2023", "preservacion_2024", "preservacion_2025",
    "comercial", "maderable", "navideno", "agave", "celulosico", "dendroenergeticos", "follaje", "biocombustible",
    "agroforestal", "otros", "mantenimiento_2023", "mantenimiento_2024", "mantenimiento_2025",
}
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


class PlanPago(BaseModel):
    referencia: int
    monto: Decimal | None
    porcentaje: int | None = Field(ge=0, le=100)
    inicial: Decimal | None
    segunda: Decimal | None
    estado_segunda: Literal["", "reintegro", "espera_primero", "espera_informe", "cubierta", "sin_oficio"]
    motivo: str
    texto: str
    requiere_segunda: bool

    @model_validator(mode="after")
    def coherente(self):
        completo = self.monto is not None and self.porcentaje is not None
        if (self.inicial is not None) != completo:
            raise ValueError("La primera ministración no corresponde al corte")
        if (self.segunda is not None) != (completo and self.porcentaje < 100):
            raise ValueError("El número de ministraciones no corresponde al corte")
        if bool(self.estado_segunda) != (self.segunda is not None):
            raise ValueError("Falta el estado de la segunda orden")
        if self.requiere_segunda != (self.segunda is not None and self.segunda > 0):
            raise ValueError("La segunda ministración no corresponde al saldo")
        return self


class Condiciones(BaseModel):
    referencia: int
    titulo: Literal["Contrato de adhesión", "Convenio de concertación"]
    plazo: str
    nota: str


class Resultado(BaseModel):
    resultado: Literal["cumplio", "proporcional", "incumplimiento"]
    acreditada: float | None = Field(ge=0)
    reintegro: Decimal | None


COTIZACIONES = TypeAdapter(list[Cotizacion])
PLANES = TypeAdapter(list[PlanPago])
CONDICIONES = TypeAdapter(list[Condiciones])
RESULTADO = TypeAdapter(Resultado)
COMPROMISOS = TypeAdapter(list[str])


def _texto(numero):
    return None if numero is None else str(numero)


def _marcas(datos: dict) -> list[str]:
    return [clave for clave, valor in datos.items() if clave.startswith(("etf_", "fsc_")) and valor == "si"]


def _cantidad_lista(valor) -> float | None:
    # Compatibilidad con numeroCampo de la lista. También admitía coma decimal.
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        return None
    try:
        numero = float(str(valor).strip().replace(",", "."))
    except ValueError:
        return None
    return numero if isfinite(numero) else None


def datos_cotizacion(fila) -> dict:
    dictamen = (fila.validacion_superficie or {}).get("dictamen_superficie") or {}
    superficie = _cantidad_lista(dictamen.get("superficie_asignada"))
    if superficie is None:
        superficie = _cantidad_lista(dictamen.get("superficie_factible"))
    datos = fila.datos_tecnicos or {}
    visita = (fila.informe_visita or {}).get("datos") or {}
    cantidades = {k: n for k in CANTIDADES | {"reforestacion", "superficie_navidad"}
                  if (n := _cantidad_lista(datos.get(k))) is not None}
    return {
        "referencia": fila.id, "programa": fila.programa, "hectareas": superficie,
        "cantidades": cantidades, "marcas": _marcas(datos),
        "tiene_certificado": bool(fila.tiene_certificado),
        "cuenca_alta": _cantidad_lista(visita.get("cuenca_alta")) if isinstance(visita.get("cuenca_alta"), str) else None,
        "cuenca_media": _cantidad_lista(visita.get("cuenca_media")) if isinstance(visita.get("cuenca_media"), str) else None,
    }


def cotizaciones(datos: list[dict]) -> dict[int, Cotizacion]:
    if not datos:
        return {}
    importes = evaluar(settings.formalizacion_seguimiento_url, "/cotizaciones", datos, COTIZACIONES)
    verificar_referencias([i.referencia for i in importes], [d["referencia"] for d in datos])
    return {i.referencia: i for i in importes}


def datos_pago(fila, marcas: dict[str, dict]) -> dict:
    datos = fila.datos_tecnicos or {}
    visita = (fila.informe_visita or {}).get("datos") or {}
    guardado = (marcas.get(fila.programa) or {}).get(str(fila.id))
    proporcional = next((v for v in fila.visitas if v.resultado == "proporcional"), None)
    primero = next((p for p in fila.pedidos if p.orden == 1), None)
    return {
        "referencia": fila.id, "programa": fila.programa, "hectareas": _texto(hectareas(fila)),
        "publicado": int(guardado) if guardado else None,
        "cantidades": {k: str(valor) for k in CANTIDADES if (valor := numero_superficie(datos.get(k))) is not None},
        "marcas": _marcas(datos),
        "tiene_certificado": bool(fila.tiene_certificado),
        "cuenca_alta": _texto(numero_superficie(visita.get("cuenca_alta"))),
        "cuenca_media": _texto(numero_superficie(visita.get("cuenca_media"))),
        "proporcional": proporcional is not None,
        "acreditada": _texto(proporcional.superficie_acreditada) if proporcional else None,
        "incumplimiento": es_incumplimiento(fila),
        "primero_avisado": primero is not None and primero.estado == "avisado",
        "informe_listo": fila.informe_marca == "completo" and paquete_listo(fila),
    }


def planes_de_pago(filas, marcas: dict[str, dict]) -> dict[int, PlanPago]:
    datos = [datos_pago(fila, marcas) for fila in filas]
    if not datos:
        return {}
    planes = evaluar(settings.formalizacion_seguimiento_url, "/ministraciones", datos, PLANES)
    verificar_referencias([p.referencia for p in planes], [f["referencia"] for f in datos])
    return {p.referencia: p for p in planes}


def fecha_publicacion(valor) -> str:
    return f"{valor.day} {MESES[valor.month - 1]} {valor.year}" if valor else ""


def condiciones_adhesion(filas, instrumento: str = "adhesion") -> dict[int, Condiciones]:
    datos = [{
        "referencia": f.id, "programa": f.programa, "navidad": es_navidad(f),
        "publicacion": fecha_publicacion(f.resolucion.fecha_resolucion) if f.resolucion else "",
        "hectareas": _texto(hectareas(f)), "instrumento": instrumento,
    } for f in filas]
    if not datos:
        return {}
    condiciones = evaluar(settings.formalizacion_seguimiento_url, "/adhesiones", datos, CONDICIONES)
    verificar_referencias([p.referencia for p in condiciones], [d["referencia"] for d in datos])
    return {p.referencia: p for p in condiciones}


def validar_compromisos(textos: list[str]) -> list[str]:
    limpios = evaluar(settings.formalizacion_seguimiento_url, "/compromisos", textos, COMPROMISOS)
    if not limpios or limpios != [x.strip() for x in textos if x.strip()]:
        raise HTTPException(502, "La respuesta no corresponde a los compromisos solicitados")
    return limpios


def evaluar_visita(fila, resultado: str, causa: str, superficie: str) -> Resultado:
    datos = {
        "programa": fila.programa, "resultado": resultado, "ya_registrado": any(v.resultado for v in fila.visitas),
        "causa": causa, "acreditada": superficie, "asignada": _texto(hectareas(fila)),
        "avisados": [str(p.monto) for p in fila.pedidos if p.estado == "avisado"],
    }
    visita = evaluar(settings.formalizacion_seguimiento_url, "/seguimiento", datos, RESULTADO)
    if visita.resultado != resultado or (visita.reintegro is not None) != (resultado == "incumplimiento"):
        raise HTTPException(502, "El resultado no corresponde a la visita")
    return visita
