"""Frontera del dictamen jurídico tras MIG-01: proyección, custodia y reversión."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infraestructura.base_datos import Base, sesion
from app.infraestructura.configuracion import settings
from app.infraestructura.modelos import DocumentoSolicitud, Solicitud
from app.main import app


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        fila = Solicitud(
            id=1, cuenta_id=1, convocatoria_id=1, programa="CC", nombre_solicitante="Prueba",
            delegacion="Toluca", estado="recibida", folio="PB-0001", superficie_ha=12,
            wkt="POLYGON((0 0, 1 0, 1 1, 0 0))",
        )
        db.add(fila)
        db.flush()
        documento = DocumentoSolicitud(
            solicitud_id=1, clase="identificacion", nombre="identificacion.pdf",
            titulo="Identificación", ruta="identificacion.pdf",
        )
        db.add(documento)
        db.flush()
        fila.revision_juridica = [
            {"archivo_id": documento.id, "borrador": {"version": 2, "correcto": None}},
        ]
        db.commit()

    def db_prueba():
        with Session() as db:
            yield db

    app.dependency_overrides[sesion] = db_prueba
    monkeypatch.setattr(settings, "archivos_dir", str(tmp_path))
    with TestClient(app) as cliente:
        yield cliente, Session
    app.dependency_overrides.clear()
    engine.dispose()


def cabeceras(puesto="unidad_juridica", clase="personal", usuario="7"):
    return {
        "X-Interno": settings.interno_token,
        "X-Usuario-Id": usuario,
        "X-Clase": clase,
        "X-Puesto": puesto,
        "X-Delegacion": "",
    }


def acto(*, operacion="op-1", version=1, marca="procedente", correcto=True, nota=""):
    return {
        "operacion_id": operacion,
        "version": version,
        "marca": marca,
        "estado": "dictaminada_juridico",
        "criterio": "Elegibilidad del programa",
        "emisor": "Unidad Jurídica",
        "revision": [
            {
                "archivo_id": 1,
                "correcto": correcto,
                "nota": nota,
                "nota_subsanacion": "",
                "titulo": "Identificación",
                "area": "unidad_juridica",
                "usuario_id": 9,
                "fecha": "2026-12-16T10:00:00+00:00",
                "historial": [],
            }
        ],
    }


def test_contexto_lectura_y_permisos(entorno):
    cliente, _ = entorno
    ruta = "/interno/v1/solicitudes/1/dictamen-juridico/contexto"
    respuesta = cliente.get(ruta, headers=cabeceras())
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    assert datos["solicitud_id"] == 1 and datos["version"] == 0 and datos["estado"] == "recibida"
    assert datos["documentos"] == [{"archivo_id": 1, "titulo": "Identificación", "version": 2}]
    assert cliente.get(ruta, headers=cabeceras("area_tecnica")).status_code == 403
    assert cliente.get(ruta, headers=cabeceras("orquestador", "servicio", "0")).status_code == 200


def test_proyeccion_idempotente_con_custodia_documental(entorno):
    cliente, Session = entorno
    ruta = "/interno/v1/solicitudes/1/dictamen-juridico/proyeccion"
    servicio = cabeceras("orquestador", "servicio", "0")
    assert cliente.post(ruta, headers=cabeceras(), json=acto()).status_code == 403
    primera = cliente.post(ruta, headers=servicio, json=acto())
    assert primera.status_code == 200, primera.text
    datos = primera.json()
    assert datos["solicitud"]["dictamen_juridico"] == "procedente"
    assert datos["solicitud"]["estado"] == "dictaminada_juridico"
    assert datos["proyeccion"]["version"] == 1 and datos["proyeccion"]["documento_id"]
    documento_id = datos["proyeccion"]["documento_id"]
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.dictamen_version == 1 and fila.estado == "dictaminada_juridico"
        documento = db.get(DocumentoSolicitud, documento_id)
        assert documento.clase == "fo_pb_505" and (Path(settings.archivos_dir) / "solicitudes" / "1" / documento.ruta).exists()
        assert len([d for d in fila.documentos if d.clase == "fo_pb_505"]) == 1

    repetida = cliente.post(ruta, headers=servicio, json=acto())
    assert repetida.status_code == 200 and repetida.json()["proyeccion"]["documento_id"] == documento_id
    with Session() as db:
        assert len([d for d in db.get(Solicitud, 1).documentos if d.clase == "fo_pb_505"]) == 1
    assert cliente.post(ruta, headers=servicio, json=acto(operacion="op-2")).status_code == 409
    assert cliente.post(ruta, headers=servicio, json=acto(operacion="op-3", version=5)).status_code == 409


def test_dictamen_no_procedente_y_reversion(entorno):
    cliente, Session = entorno
    ruta = "/interno/v1/solicitudes/1/dictamen-juridico/proyeccion"
    servicio = cabeceras("orquestador", "servicio", "0")
    respuesta = cliente.post(
        ruta, headers=servicio, json=acto(marca="no_procedente", correcto=False, nota="Documento ilegible")
    )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["solicitud"]["dictamen_juridico"] == "no_procedente"

    reversion = "/interno/v1/solicitudes/1/dictamen-juridico/reversion"
    cuerpo = {"operacion_id": "rev-1", "version": 2, "motivo": "Error de captura"}
    vuelta = cliente.post(reversion, headers=cabeceras(), json=cuerpo)
    assert vuelta.status_code == 200, vuelta.text
    assert vuelta.json()["solicitud"]["estado"] == "recibida"
    assert vuelta.json()["solicitud"]["dictamen_juridico"] == ""
    assert vuelta.json()["solicitud"]["revision_juridica"][0]["borrador"]["version"] == 2
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.dictamen_version == 2 and not [d for d in fila.documentos if d.clase == "fo_pb_505"]
    repetida = cliente.post(reversion, headers=cabeceras(), json=cuerpo)
    assert repetida.status_code == 200 and repetida.json()["proyeccion"] == vuelta.json()["proyeccion"]
    assert cliente.post(reversion, headers=cabeceras(), json={**cuerpo, "operacion_id": "rev-2"}).status_code == 409

    nueva = cliente.post(ruta, headers=servicio, json=acto(operacion="op-3", version=3))
    assert nueva.status_code == 200, nueva.text
    assert nueva.json()["proyeccion"]["version"] == 3


def test_escritor_anterior_deshabilitado_sin_escritura(entorno):
    cliente, Session = entorno
    respuesta = cliente.post(
        "/interno/v1/solicitudes/1/dictamen-juridico",
        headers=cabeceras(),
        data={"procede": "procedente", "documentos": "[]"},
    )
    assert respuesta.status_code == 410
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.estado == "recibida" and fila.dictamen_juridico == "" and fila.dictamen_version == 0


def test_exportacion_solo_lectura(entorno):
    cliente, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = "dictaminada_juridico"
        fila.dictamen_juridico = "procedente"
        fila.revision_juridica = [{"archivo_id": 1, "correcto": True, "titulo": "Identificación"}]
        documento = DocumentoSolicitud(
            solicitud_id=1, clase="fo_pb_505", nombre="Dictamen jurídico.pdf",
            titulo="Dictamen jurídico", ruta="dictamen.pdf",
        )
        db.add(documento)
        db.commit()
        ruta = Path(settings.archivos_dir) / "solicitudes" / "1" / "dictamen.pdf"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(b"%PDF-1.4 dictamen")
        documento_id = documento.id
    exportado = cliente.get("/interno/v1/dictamenes-juridicos/exportar", headers=cabeceras("orquestador", "servicio", "0"))
    assert exportado.status_code == 200, exportado.text
    registro = exportado.json()["registros"][0]
    assert registro["solicitud_id"] == 1 and registro["marca"] == "procedente"
    assert registro["documento"]["id"] == documento_id and len(registro["documento"]["sha256"]) == 64
    assert registro["huella"]
    assert cliente.get("/interno/v1/dictamenes-juridicos/exportar", headers=cabeceras("area_tecnica")).status_code == 403


def test_migraciones_0040_a_0042_ida_y_vuelta(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text

    base = tmp_path / "expediente.sqlite"
    monkeypatch.setenv("SYNC_DATABASE_URL", f"sqlite:///{base}")
    engine = create_engine(f"sqlite:///{base}")
    with engine.begin() as conexion:
        conexion.execute(text("CREATE TABLE solicitud (id INTEGER PRIMARY KEY)"))
        conexion.execute(text("CREATE TABLE resolucion_comite (id INTEGER PRIMARY KEY)"))
        conexion.execute(text(
            "CREATE TABLE movimiento_presupuesto ("
            "id INTEGER PRIMARY KEY, programa VARCHAR(8) NOT NULL, tipo VARCHAR(32) NOT NULL, "
            "monto INTEGER NOT NULL, fecha DATE NOT NULL, motivo TEXT NOT NULL DEFAULT '', "
            "acuerdo VARCHAR(120) NOT NULL DEFAULT '', origen VARCHAR(40) NOT NULL DEFAULT '', "
            "sesion VARCHAR(120) NOT NULL DEFAULT '', detalle JSON, usuario_id INTEGER NOT NULL, "
            "creado_en DATETIME NOT NULL)"
        ))
        conexion.execute(text(
            "INSERT INTO movimiento_presupuesto VALUES "
            "(1, 'CC', 'bolsa_asignada', 100, '2026-02-01', '', '', 'estado', '', NULL, 1, '2026-02-01'),"
            "(2, 'CC', 'aportacion', 50, '2025-12-30', '', '', 'federacion', '', NULL, 1, '2025-12-30')"
        ))
        conexion.execute(text(
            "CREATE UNIQUE INDEX uq_bolsa_asignada ON movimiento_presupuesto (programa) "
            "WHERE tipo = 'bolsa_asignada'"
        ))
        conexion.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        conexion.execute(text("INSERT INTO alembic_version VALUES ('20261216_0039')"))
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    command.upgrade(config, "head")
    inspector = inspect(engine)
    assert "dictamen_juridico_proyeccion" in inspector.get_table_names()
    assert "dictamen_version" in {c["name"] for c in inspector.get_columns("solicitud")}
    columnas = {c["name"] for c in inspector.get_columns("movimiento_presupuesto")}
    assert {"ejercicio", "fuente", "operacion_id"} <= columnas
    assert "movimiento_presupuesto_revision" in inspector.get_table_names()
    columnas_resolucion = {c["name"] for c in inspector.get_columns("resolucion_comite")}
    assert {"acto_id", "version_acto", "origen_acto"} <= columnas_resolucion
    indices = {i["name"] for i in inspector.get_indexes("movimiento_presupuesto")}
    assert {"uq_bolsa_asignada_ejercicio", "uq_bolsa_asignada_sin_ejercicio"} <= indices
    assert "uq_bolsa_asignada" not in indices
    with engine.connect() as conexion:
        filas = conexion.execute(text(
            "SELECT id, ejercicio, fuente FROM movimiento_presupuesto ORDER BY id"
        )).all()
        assert filas == [(1, 2026, "estado"), (2, None, "federacion")]
        revisados = conexion.execute(text(
            "SELECT movimiento_id FROM movimiento_presupuesto_revision"
        )).scalars().all()
        assert revisados == [2]
    command.downgrade(config, "20261216_0039")
    inspector = inspect(engine)
    assert "dictamen_juridico_proyeccion" not in inspector.get_table_names()
    assert "dictamen_version" not in {c["name"] for c in inspector.get_columns("solicitud")}
    assert "movimiento_presupuesto_revision" not in inspector.get_table_names()
    assert not {"ejercicio", "fuente", "operacion_id"} & {
        c["name"] for c in inspector.get_columns("movimiento_presupuesto")
    }
    assert not {"acto_id", "version_acto", "origen_acto"} & {
        c["name"] for c in inspector.get_columns("resolucion_comite")
    }
    engine.dispose()
