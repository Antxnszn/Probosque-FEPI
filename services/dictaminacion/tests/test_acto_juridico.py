"""Acto jurídico: invariantes, persistencia, idempotencia, concurrencia, migración y reversión."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import inspect, select

from app.aplicacion import actos_juridicos as casos
from app.general.acto_juridico import Conflicto, contexto, marcas, validar_emision
from app.infraestructura.configuracion import settings
from app.infraestructura.modelos import DictamenJuridico, EventoDictamenJuridico

RAIZ = Path(__file__).resolve().parents[1]
INTERNO = {"X-Interno": settings.interno_token}


def cabeceras(puesto="unidad_juridica", clase="personal", usuario="7"):
    return {**INTERNO, "X-Clase": clase, "X-Puesto": puesto, "X-Usuario-Id": usuario}


def fotografia(*, solicitud_id=1, estado="recibida", version=0, dictamen="", documentos=None, revision=None):
    documentos = documentos if documentos is not None else [
        {"archivo_id": 11, "titulo": "Identificación", "version": 2},
        {"archivo_id": 12, "titulo": "CURP", "version": 0},
    ]
    revision = revision if revision is not None else [{"archivo_id": 11, "borrador": {"version": 2}}, {"archivo_id": 12}]
    return {
        "solicitud_id": solicitud_id,
        "programa": "CC",
        "estado": estado,
        "version": version,
        "dictamen": dictamen,
        "revision": revision,
        "documentos": documentos,
        "folio": "PB-0001",
        "nombre_solicitante": "Persona Sintética",
    }


def marcas_completas(*, correcto=True, nota="", version_11=2):
    return [
        {"archivo_id": 11, "correcto": correcto, "nota": nota, "version": version_11},
        {"archivo_id": 12, "correcto": True, "version": 0},
    ]


def emitir(cliente, *, operacion="op-1", procede="procedente", contexto=None, documentos=None, puesto="unidad_juridica"):
    return cliente.post(
        "/interno/v1/dictamenes-juridicos",
        json={
            "contexto": contexto or fotografia(),
            "procede": procede,
            "documentos": documentos if documentos is not None else marcas_completas(),
            "emisor": "Unidad Jurídica",
        },
        headers={**cabeceras(puesto), "X-Operacion-ID": operacion},
    )


def test_invariantes_documentales_y_de_estado():
    fila = contexto(fotografia())
    with pytest.raises(Conflicto, match="recibida"):
        validar_emision(contexto(fotografia(estado="enviada")), "procedente", marcas(marcas_completas()),
                        7, criterio="c", error_documento="")
    with pytest.raises(ValueError, match="Falta marcar"):
        validar_emision(fila, "procedente", marcas(marcas_completas()[:1]), 7, criterio="c", error_documento="")
    with pytest.raises(Conflicto, match="revisión cambió"):
        validar_emision(fila, "procedente", marcas(marcas_completas(version_11=1)), 7, criterio="c", error_documento="")
    with pytest.raises(ValueError, match="observaciones"):
        validar_emision(fila, "no_procedente", marcas(marcas_completas(correcto=False)), 7, criterio="c", error_documento="")
    with pytest.raises(ValueError, match="tache"):
        validar_emision(fila, "procedente", marcas(marcas_completas(correcto=False, nota="falta")),
                        7, criterio="c", error_documento="Un dictamen procedente no lleva apartados marcados con tache")
    final = validar_emision(fila, "no_procedente", marcas(marcas_completas(correcto=False, nota="falta")),
                            7, criterio="c", error_documento="")
    assert final.marca == "no_procedente" and final.revision[0]["area"] == "unidad_juridica"


def test_permisos_y_emision_idempotente(cliente):
    assert cliente.post("/interno/v1/dictamenes-juridicos", json={}).status_code == 401
    assert emitir(cliente, puesto="area_tecnica").status_code == 403
    primera = emitir(cliente)
    assert primera.status_code == 200, primera.text
    acto = primera.json()
    assert acto["marca"] == "procedente" and acto["version"] == 1
    assert acto["estado"] == "dictaminada_juridico" and acto["documento_estado"] == "pendiente"
    repetida = emitir(cliente)
    assert repetida.status_code == 200 and repetida.json() == acto
    # La misma clave devuelve el acto original aunque el contexto ya haya avanzado.
    distinta = emitir(cliente, operacion="op-1", contexto=fotografia(version=1), documentos=marcas_completas(version_11=1))
    assert distinta.status_code == 200 and distinta.json() == acto
    otra = emitir(cliente, operacion="op-2")
    assert otra.status_code == 409


def test_no_procedente_y_consulta(cliente):
    respuesta = emitir(cliente, procede="no_procedente", documentos=marcas_completas(correcto=False, nota="ilegible"))
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["marca"] == "no_procedente"
    consulta = cliente.get("/interno/v1/dictamenes-juridicos/1", headers=cabeceras())
    assert consulta.status_code == 200 and consulta.json()["marca"] == "no_procedente"
    assert cliente.get("/interno/v1/dictamenes-juridicos/2", headers=cabeceras()).json() is None


def test_documento_reversion_y_nueva_emision(cliente):
    assert emitir(cliente).status_code == 200
    documento = cliente.post(
        "/interno/v1/dictamenes-juridicos/1/documento",
        json={"documento_id": 55, "ruta": "dictamen-juridico-1.pdf", "huella": "a" * 64},
        headers={**cabeceras("orquestador", "servicio"), "X-Operacion-ID": "doc-1"},
    )
    assert documento.status_code == 200, documento.text
    assert documento.json()["documento_estado"] == "confirmado" and documento.json()["documento_id"] == 55
    repetido = cliente.post(
        "/interno/v1/dictamenes-juridicos/1/documento",
        json={"documento_id": 55, "ruta": "dictamen-juridico-1.pdf", "huella": "a" * 64},
        headers={**cabeceras("orquestador", "servicio"), "X-Operacion-ID": "doc-1"},
    )
    assert repetido.status_code == 200 and repetido.json()["version"] == 1

    reversion = cliente.post(
        "/interno/v1/dictamenes-juridicos/1/reversion",
        json={"motivo": "Error de captura"}, headers={**cabeceras(), "X-Operacion-ID": "rev-1"},
    )
    assert reversion.status_code == 200, reversion.text
    assert reversion.json()["revertido"] is True and reversion.json()["version"] == 2
    repetida = cliente.post(
        "/interno/v1/dictamenes-juridicos/1/reversion",
        json={"motivo": "Error de captura"}, headers={**cabeceras(), "X-Operacion-ID": "rev-1"},
    )
    assert repetida.status_code == 200 and repetida.json() == reversion.json()
    assert cliente.post(
        "/interno/v1/dictamenes-juridicos/1/reversion",
        json={"motivo": "Otra"}, headers={**cabeceras(), "X-Operacion-ID": "rev-2"},
    ).status_code == 409

    nueva = emitir(
        cliente,
        operacion="op-3",
        contexto=fotografia(version=2),
    )
    assert nueva.status_code == 200, nueva.text
    assert nueva.json()["version"] == 3 and nueva.json()["revertido"] is False


def test_concurrencia_una_sola_emision(sesiones):
    barrera = Barrier(2)

    def intento(operacion):
        with sesiones() as db:
            barrera.wait(timeout=10)
            try:
                return casos.emitir(
                    db,
                    datos_contexto=fotografia(),
                    procede="procedente",
                    documentos=marcas_completas(),
                    emisor="Unidad Jurídica",
                    actor={"id": 7, "clase": "personal", "puesto": "unidad_juridica", "delegacion": ""},
                    operacion_id=operacion,
                )
            except Conflicto as exc:
                return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(intento, ["op-a", "op-b"]))
    exits = [r for r in resultados if isinstance(r, dict)]
    errores = [r for r in resultados if isinstance(r, str)]
    assert len(exits) == 1 and len(errores) == 1
    with sesiones() as db:
        assert db.scalar(select(DictamenJuridico).where(DictamenJuridico.solicitud_id == 1)).version == 1
        assert len(db.scalars(select(EventoDictamenJuridico)).all()) == 1


def registro(solicitud_id, *, marca="procedente", documento_id=None):
    return {
        "solicitud_id": solicitud_id,
        "programa": "CC",
        "marca": marca,
        "revision": [{"archivo_id": 11, "correcto": True, "titulo": "Identificación"}],
        "documento": {"id": documento_id, "ruta": f"dictamen-{solicitud_id}.pdf"} if documento_id else None,
        "huella": f"huella-{solicitud_id}-{marca}",
    }


def test_importacion_reconciliacion_y_reversion(cliente):
    registros = [registro(1, documento_id=10), registro(2, marca="no_procedente")]
    importar = cliente.post(
        "/interno/v1/dictamenes-juridicos/importar",
        json={"lote": "prueba", "registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert importar.status_code == 200, importar.text
    assert importar.json()["importados"] == 2
    repetida = cliente.post(
        "/interno/v1/dictamenes-juridicos/importar",
        json={"lote": "prueba", "registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert repetida.json()["existentes"] == 2 and repetida.json()["importados"] == 0
    reconciliacion = cliente.post(
        "/interno/v1/dictamenes-juridicos/reconciliar",
        json={"registros": registros}, headers=cabeceras("orquestador", "servicio"),
    )
    assert reconciliacion.status_code == 200 and reconciliacion.json()["cuadra"] is True
    assert reconciliacion.json()["origen"] == 2 and reconciliacion.json()["destino"] == 2

    expediente = cliente.get("/interno/v1/dictamenes-juridicos/exportar", headers=cabeceras("orquestador", "servicio"))
    assert expediente.status_code == 200 and expediente.json()["total"] == 2

    reversion = cliente.post(
        "/interno/v1/dictamenes-juridicos/importar/revertir",
        json={"lote": "prueba"},
        headers={**cabeceras("orquestador", "servicio"), "X-Operacion-ID": "rev-lote"},
    )
    assert reversion.status_code == 200, reversion.text
    assert sorted(reversion.json()["revertidos"]) == [1, 2]
    posterior = cliente.post(
        "/interno/v1/dictamenes-juridicos/reconciliar",
        json={"registros": registros}, headers=cabeceras("orquestador", "servicio"),
    )
    assert posterior.json()["cuadra"] is False
    assert {d["motivo"] for d in posterior.json()["diferencias"]} == {"Acto revertido"}
    de_nuevo = cliente.post(
        "/interno/v1/dictamenes-juridicos/importar",
        json={"lote": "prueba-2", "registros": registros},
        headers=cabeceras("orquestador", "servicio"),
    )
    assert de_nuevo.json()["importados"] == 2
    final = cliente.post(
        "/interno/v1/dictamenes-juridicos/reconciliar",
        json={"registros": registros}, headers=cabeceras("orquestador", "servicio"),
    )
    assert final.json()["cuadra"] is True


def test_migracion_alembic_ida_y_vuelta(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config

    base = tmp_path / "migracion.sqlite"
    monkeypatch.setenv("SYNC_DATABASE_URL", f"sqlite:///{base}")
    config = Config(str(RAIZ / "alembic.ini"))
    config.set_main_option("script_location", str(RAIZ / "alembic"))
    command.upgrade(config, "head")
    engine = __import__("sqlalchemy").create_engine(f"sqlite:///{base}")
    inspector = inspect(engine)
    columnas = {c["name"] for c in inspector.get_columns("dictamen_juridico")}
    assert {"version", "marca", "revision", "documento_estado", "origen"} <= columnas
    assert "dictamen_juridico_evento" in inspector.get_table_names()
    assert "sesion_comite" in inspector.get_table_names() and "sesion_comite_evento" in inspector.get_table_names()
    assert "resolucion_comite" in inspector.get_table_names()
    assert {"resolucion_comite_evento", "publicacion_resolucion"} <= set(inspector.get_table_names())
    assert {"verificacion_comision", "verificacion_comision_evento"} <= set(inspector.get_table_names())
    tecnicas = {c["name"] for c in inspector.get_columns("dictamen_tecnico")}
    assert {"version", "marca", "gabinete", "superficie", "documento_estado"} <= tecnicas
    assert "dictamen_tecnico_evento" in inspector.get_table_names()
    command.downgrade(config, "20261102_0002")
    inspector = inspect(engine)
    columnas = {c["name"] for c in inspector.get_columns("dictamen_juridico")}
    assert "version" not in columnas and "marca" not in columnas
    assert "dictamen_juridico_evento" not in inspector.get_table_names()
    tecnicas = {c["name"] for c in inspector.get_columns("dictamen_tecnico")}
    assert "version" not in tecnicas and "gabinete" not in tecnicas
    assert "dictamen_tecnico_evento" not in inspector.get_table_names()
    assert "sesion_comite" not in inspector.get_table_names()
    command.upgrade(config, "head")
    assert "dictamen_juridico_evento" in inspect(engine).get_table_names()
    engine.dispose()
