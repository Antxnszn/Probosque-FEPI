"""Casos de uso del cierre, el pase a gestión documental y las quejas.

Coordinan las reglas del expediente, las decisiones de Métricas y Formalización,
la generación documental y la persistencia. No conocen FastAPI.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.general.cierre import piezas as piezas_cierre
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado, SinPermiso
from app.general.periodo import CIERRE_ARCHIVOS, en_periodo
from app.general.reintegro import CAUSAS
from app.general.superficie import hectareas as superficie_pago
from app.infraestructura.clientes.formalizacion import planes_de_pago
from app.infraestructura.clientes.metricas import evaluar_cierres, indicadores as calcular_indicadores
from app.infraestructura.persistencia.presupuesto import marcas_publicadas
from app.infraestructura.documentos.cierre import (
    dinero,
    pdf_administrativo,
    pdf_pagos,
    pdf_predio,
)
from app.infraestructura.modelos import Queja, Solicitud
from app.infraestructura.persistencia.documentos import guardar_archivo
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.solicitudes import CARGA, fila_de, marcar
from app.programas.periodo import paquete_listo, periodo_de

TIPOS = {"cierre", "terminacion", "reintegro"}


def resultados_archivo(filas, marcas: dict[str, dict]) -> dict[int, str]:
    # La marca de lista publicada es la fuente autorizada del importe, igual que
    # en pedidos y entregas. El cierre no vuelve a cotizar con otra fórmula (H03).
    con_avisos = [
        fila
        for fila in filas
        if any(p.estado == "avisado" for p in fila.pedidos) and not (fila.reintegro and fila.reintegro.deposito_en)
    ]
    planes = planes_de_pago(con_avisos, marcas)
    datos = []
    for fila in filas:
        depositado = bool(fila.reintegro and fila.reintegro.deposito_en)
        avisados = [pedido.orden for pedido in fila.pedidos if pedido.estado == "avisado"]
        datos.append(
            {
                "referencia": fila.id,
                "programa": fila.programa,
                "estado": fila.estado,
                "cerrado": bool(fila.cierre_tipo),
                "en_periodo": en_periodo(fila),
                "depositado": depositado,
                "informe_completo": fila.informe_marca == "completo",
                "paquete_listo": paquete_listo(fila),
                "pedidos": len(fila.pedidos),
                "avisados": avisados,
                "requiere_segunda": planes[fila.id].requiere_segunda if fila.id in planes else False,
            }
        )
    return evaluar_cierres(datos)


def resultado_archivo(fila: Solicitud, marcas: dict[str, dict]) -> str:
    return resultados_archivo([fila], marcas)[fila.id]


def _resumen(fila: Solicitud, resultado: str) -> str:
    if resultado == "reintegro" and fila.reintegro is not None:
        return f"Depósito registrado. {dinero(fila.reintegro.monto)}."
    if any(pedido.orden == 2 and pedido.estado == "avisado" for pedido in fila.pedidos):
        return "Paquete completo. Segunda ministración avisada."
    return "Paquete completo. Ministración avisada."


def _fecha_pase(fila: Solicitud) -> str:
    documento = next((item for item in fila.documentos if item.clase == "expediente_pagos"), None)
    if documento is None or documento.creado_en is None:
        return ""
    return documento.creado_en.date().isoformat()


def _documentos_programa(fila: Solicitud) -> str:
    politica = periodo_de(fila.programa)
    titulos = [titulo for _, _, titulo in (*politica.informe, *politica.delegacion)]
    if not titulos:
        return ""
    return f" Documentos de este programa: {'; '.join(titulos)}."


def _notas(fila: Solicitud) -> dict[str, str]:
    if fila.cierre_tipo == "reintegro" and fila.reintegro is not None:
        pagos = f"Primera ministración avisada y reintegro depositado de {dinero(fila.reintegro.monto)}."
        asignada = superficie_pago(fila)
        predio = "Predio, municipio, delegación y superficie acreditada."
        if fila.reintegro.superficie_acreditada is not None and asignada is not None:
            predio = f"Predio, municipio, delegación, {asignada:g} ha asignadas y {fila.reintegro.superficie_acreditada:g} ha acreditadas."
        elif fila.reintegro.superficie_acreditada is not None:
            predio = f"Predio, municipio, delegación y {fila.reintegro.superficie_acreditada:g} ha acreditadas."
        administrativo = f"Recepción, dictámenes, resolución y resultado de reintegro. {_documentos_programa(fila)}"
        if fila.reintegro.acuerdo:
            administrativo = f"Recepción, dictámenes, resolución, acuerdo {fila.reintegro.acuerdo} y resultado de reintegro. {_documentos_programa(fila)}"
        return {"pagos": pagos, "predio": predio, "administrativo": administrativo}
    pagos = (
        "Primera y segunda ministración avisadas."
        if any(pedido.orden == 2 and pedido.estado == "avisado" for pedido in fila.pedidos)
        else "Ministración avisada."
    )
    return {
        "pagos": pagos,
        "predio": "Predio, visita técnica y polígono del shapefile.",
        "administrativo": f"Recepción, dictámenes, resolución, paquete completo y resultado de cierre.{_documentos_programa(fila)}",
    }


def _hechos(fila: Solicitud) -> list[dict]:
    hechos: list[dict] = []
    if fila.reintegro is not None and fila.reintegro.deposito_en:
        caso = fila.reintegro
        hechos.append({"etiqueta": "Hallazgo", "valor": CAUSAS.get(caso.causa, caso.causa)})
        if caso.acuerdo:
            hechos.append({"etiqueta": "Acuerdo", "valor": caso.acuerdo})
        hechos.append({"etiqueta": "Depósito", "valor": f"{caso.deposito_en.isoformat()} · {dinero(caso.monto)}"})
        hechos.append({"etiqueta": "Segunda ministración", "valor": "No se pidió"})
        return hechos
    if fila.aviso_termino:
        hechos.append({"etiqueta": "Aviso de término", "valor": fila.aviso_termino.isoformat()})
    verificacion = next((visita for visita in fila.visitas if visita.cierre), None)
    if verificacion is not None:
        hechos.append({"etiqueta": "Minuta de verificación", "valor": verificacion.fecha.isoformat()})
    if fila.informe_marca == "completo":
        hechos.append({"etiqueta": "Paquete", "valor": "Completo"})
    for pedido in sorted(fila.pedidos, key=lambda item: item.orden):
        if pedido.estado != "avisado":
            continue
        hechos.append(
            {"etiqueta": "Primera ministración" if pedido.orden == 1 else "Segunda ministración", "valor": "Avisada"}
        )
    if not hechos and superficie_pago(fila) is not None:
        hechos.append({"etiqueta": "Superficie", "valor": f"{superficie_pago(fila):g} ha"})
    return hechos


def _linea_caso(fila: Solicitud) -> str:
    from app.infraestructura.documentos.acuse import PROGRAMAS

    programa = PROGRAMAS.get(fila.programa, fila.programa)
    texto = f"{fila.nombre_predio or 'Sin predio'} · {programa} · {fila.delegacion}"
    if fila.reintegro is not None and fila.reintegro.superficie_acreditada is not None:
        asignada = superficie_pago(fila)
        if asignada is not None:
            return f"{texto} · {fila.reintegro.superficie_acreditada:g} ha de {asignada:g} ha"
    return texto


def _generar(fila: Solicitud, quien_id: int, db: Session) -> None:
    piezas = {
        "pagos": pdf_pagos(fila),
        "predio": pdf_predio(fila),
        "administrativo": pdf_administrativo(fila),
    }
    for clave, clase, titulo in CIERRE_ARCHIVOS:
        guardar_archivo(fila.id, piezas[clave], f"{clave}.pdf", clase, titulo, quien_id, db)


def _pieza_queja(fila: Queja) -> dict:
    solicitud = fila.solicitud
    return {
        "id": fila.id,
        "solicitud_id": fila.solicitud_id,
        "nombre": solicitud.nombre_solicitante,
        "programa": solicitud.programa,
        "nombre_predio": solicitud.nombre_predio,
        "texto": fila.texto,
        "respuesta": fila.respuesta or "",
    }


def _pieza_archivo(fila: Solicitud, resultado: str) -> dict:
    cierre = piezas_cierre(fila)
    notas = _notas(fila)
    for pieza in cierre["archivos"]:
        pieza["nota"] = notas.get(pieza["clave"], "")
    return {
        "id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "resultado": fila.cierre_tipo or resultado,
        "resumen": _resumen(fila, fila.cierre_tipo or resultado),
        "linea": _linea_caso(fila),
        "hechos": _hechos(fila),
        "fecha": _fecha_pase(fila),
        "pasado": bool(fila.cierre_tipo),
        "cierre": cierre,
    }


def pasar(fila: Solicitud | None, tipo: str | None, db: Session, quien: dict) -> dict:
    if fila is None or not en_periodo(fila):
        raise NoEncontrado("La solicitud no existe")
    if fila.cierre_tipo:
        raise Conflicto("El expediente ya está en gestión documental")
    marcas = marcas_publicadas(db)
    derivado = resultado_archivo(fila, marcas) if tipo is None else ""
    if tipo is None:
        tipo = derivado or "ninguno"
    if tipo not in TIPOS:
        raise DatoInvalido("El resultado es cierre o reintegro")
    if not derivado:
        derivado = resultado_archivo(fila, marcas)
    if not derivado:
        raise DatoInvalido("El apoyo todavía no está listo para gestión documental")
    if tipo != derivado:
        raise DatoInvalido("El resultado sale de lo que ya quedó en el expediente")
    fila.cierre_tipo = derivado
    fila.estado = "cerrada"
    _generar(fila, quien["id"], db)
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    db.commit()
    return _pieza_archivo(fila, derivado)


def bandeja_pase(db: Session) -> list[dict]:
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).unique().all()
    resultados = resultados_archivo(filas, marcas_publicadas(db))
    return [_pieza_archivo(fila, resultados[fila.id]) for fila in filas if resultados[fila.id]]


def detalle_pase(db: Session, solicitud_id: int) -> dict:
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila):
        raise NoEncontrado("La solicitud no existe")
    resultado = fila.cierre_tipo or resultado_archivo(fila, marcas_publicadas(db))
    if not resultado:
        raise NoEncontrado("La solicitud no existe")
    return _pieza_archivo(fila, resultado)


def bandeja_archivo(db: Session) -> list[dict]:
    filas = (
        db.scalars(
            select(Solicitud).options(*CARGA).where(Solicitud.cierre_tipo != "").order_by(Solicitud.id.desc())
        )
        .unique()
        .all()
    )
    return [_pieza_archivo(fila, fila.cierre_tipo) for fila in filas]


def detalle_archivo(db: Session, solicitud_id: int) -> dict:
    fila = fila_de(db, solicitud_id)
    if fila is None or not fila.cierre_tipo:
        raise NoEncontrado("La solicitud no existe")
    return _pieza_archivo(fila, fila.cierre_tipo)


def indicadores(db: Session, convocatoria_id: int | None = None, activas: str = "") -> list[dict]:
    consulta = select(Solicitud).options(
        selectinload(Solicitud.resolucion),
        selectinload(Solicitud.pedidos),
        selectinload(Solicitud.visitas),
    )
    if convocatoria_id is not None:
        consulta = consulta.where(Solicitud.convocatoria_id == convocatoria_id)
    elif activas == "ninguna":
        return calcular_indicadores([])
    elif activas:
        identificadores = [int(parte) for parte in activas.split(",") if parte.strip()]
        consulta = consulta.where(Solicitud.convocatoria_id.in_(identificadores or [-1]))
    filas = db.scalars(consulta).all()
    return calcular_indicadores(filas)


def presentar_queja(db: Session, solicitud_id: int, texto: str, quien: dict) -> dict:
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise NoEncontrado("La solicitud no existe")
    if fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        raise DatoInvalido("Si quien solicita no es beneficiario, la queja no se guarda")
    limpio = " ".join(texto.split())
    if not limpio:
        raise DatoInvalido("La queja necesita un texto")
    if len(limpio) > 1000:
        raise DatoInvalido("La queja admite 1000 caracteres")
    queja = Queja(solicitud_id=fila.id, cuenta_id=quien["id"], texto=limpio)
    db.add(queja)
    db.flush()
    db.refresh(queja)
    respuesta = _pieza_queja(queja)
    db.commit()
    return respuesta


def listar_quejas(db: Session, quien: dict) -> list[dict]:
    from app.general.acceso import alcance_quejas

    alcance = alcance_quejas(quien)
    if alcance == "propias":
        consulta = select(Queja).options(selectinload(Queja.solicitud)).where(Queja.cuenta_id == quien["id"])
    elif alcance == "todas":
        consulta = select(Queja).options(selectinload(Queja.solicitud))
    else:
        raise SinPermiso("Este puesto no puede hacer esa operación")
    return [_pieza_queja(fila) for fila in db.scalars(consulta.order_by(Queja.id.desc())).all()]


def responder_queja(db: Session, queja_id: int, respuesta: str, quien: dict) -> dict:
    fila = db.scalar(select(Queja).options(selectinload(Queja.solicitud)).where(Queja.id == queja_id))
    if fila is None:
        raise NoEncontrado("La queja no existe")
    if fila.respuesta:
        raise Conflicto("La queja ya tiene respuesta")
    limpio = " ".join(respuesta.split())
    if not limpio:
        raise DatoInvalido("La respuesta necesita un texto")
    if len(limpio) > 1000:
        raise DatoInvalido("La respuesta admite 1000 caracteres")
    fila.respuesta = limpio
    fila.usuario_id = quien["id"]
    fila.respondido_en = datetime.utcnow()
    db.flush()
    cuerpo = _pieza_queja(fila)
    db.commit()
    return cuerpo


def pasar_archivo(db: Session, solicitud_id: int, quien: dict) -> dict:
    return pasar(fila_de(db, solicitud_id, bloquear=True), None, db, quien)


def registrar_cierre(db: Session, solicitud_id: int, tipo: str, quien: dict) -> tuple[Solicitud, dict]:
    pieza = pasar(fila_de(db, solicitud_id, bloquear=True), tipo, db, quien)
    return fila_de(db, solicitud_id), pieza
