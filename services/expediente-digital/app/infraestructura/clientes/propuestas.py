"""Consulta de lista con una llamada por lote a cada operación interna."""

from app.infraestructura.configuracion import settings
from app.contratos.propuestas import Cotizacion, Predio, Tablero, VistaPrograma
from app.infraestructura.clientes.dictaminacion import par, situaciones
from app.infraestructura.clientes.formalizacion import cotizaciones, datos_cotizacion
from app.infraestructura.clientes.http import evaluar, verificar_referencias
from app.programas.visita import visita_de
from fastapi import HTTPException
from pydantic import TypeAdapter

TABLEROS = TypeAdapter(dict[str, Tablero])
CANTIDADES_ORDEN = {"modalidad_uno", "reforestacion", "maderable", "navideno"}


def _dictamen(fila) -> dict:
    return (fila.validacion_superficie or {}).get("dictamen_superficie") or {}


def _candidatura(fila, datos: dict, importe: Cotizacion) -> dict:
    fecha = fila.entregado_en or fila.creado_en
    puntuacion = _dictamen(fila).get("puntuacion")
    return {
        "dictamenes": par(fila),
        "programa": fila.programa,
        "fecha": fecha.isoformat() if fecha else "",
        "grupo": fila.grupo or "",
        "tiene_certificado": datos["tiene_certificado"],
        "puntuacion": puntuacion if type(puntuacion) is int else None,
        "cantidades": {k: v for k, v in datos["cantidades"].items() if k in CANTIDADES_ORDEN},
        "visita": visita_de(fila.programa).para_lista((fila.informe_visita or {}).get("datos") or {}),
        "hectareas": datos["hectareas"],
        "monto": importe.monto,
        "detalle": importe.detalle,
        "modalidad": importe.modalidad,
    }


def _vista(tablero: Tablero, filas: dict, saldo: int) -> VistaPrograma:
    referencias = [f.referencia for f in (*tablero.ordenadas, *tablero.no_factibles)] + tablero.pendientes
    verificar_referencias(sorted(referencias), sorted(filas))
    if tablero.bolsa != saldo or tablero.queda > saldo:
        raise HTTPException(502, "La propuesta no corresponde al saldo consultado")
    ordenadas = []
    for fila in tablero.ordenadas:
        solicitud = filas[fila.referencia]
        ajuste = _dictamen(solicitud).get("superficie_asignada")
        ordenadas.append(
            {
                **fila.model_dump(exclude={"referencia"}),
                "fila": Predio.model_validate(solicitud, from_attributes=True),
                "ajuste": str(ajuste) if ajuste is not None and str(ajuste).strip() else None,
            }
        )
    return VistaPrograma(
        ordenadas=ordenadas,
        no_factibles=[
            {"fila": Predio.model_validate(filas[f.referencia], from_attributes=True), "motivo": f.motivo}
            for f in tablero.no_factibles
        ],
        pendientes=len(tablero.pendientes),
        bolsa=saldo,
        queda=tablero.queda,
        comite=tablero.comite,
        publicada=any(f.resolucion is not None for f in filas.values()),
    )


def propuestas(filas: list, saldos: dict[str, int]) -> dict[str, VistaPrograma]:
    estados = situaciones(filas)
    candidatas = [f for f in filas if estados[f.id].en_lista]
    por_programa = {programa: {} for programa in saldos}
    for fila in candidatas:
        if fila.programa not in por_programa:
            raise HTTPException(422, "El programa no tiene partida para proponer una lista")
        por_programa[fila.programa][fila.id] = fila
    entradas = [datos_cotizacion(fila) for fila in candidatas]
    importes = cotizaciones(entradas)
    datos = [
        _candidatura(fila, entrada, importes[fila.id])
        for fila, entrada in zip(candidatas, entradas, strict=True)
    ]
    tableros = evaluar(
        settings.dictaminacion_url, "/propuestas", {"filas": datos, "saldos": saldos}, TABLEROS
    )
    if tableros.keys() != saldos.keys():
        raise HTTPException(502, "La propuesta no corresponde a las partidas solicitadas")
    return {p: _vista(tableros[p], por_programa[p], saldo) for p, saldo in saldos.items()}
