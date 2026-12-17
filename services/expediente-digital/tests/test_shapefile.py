"""Persistencia del shapefile del predio en el almacenamiento y el agregado."""

from pathlib import Path

import shapefile
from test_validacion_superficie import entorno  # noqa: F401

from app.infraestructura.configuracion import settings
from app.infraestructura.modelos import Solicitud


def piezas(puntos, carpeta):
    base = carpeta / "origen"
    with shapefile.Writer(str(base), shapeType=shapefile.POLYGON) as escritor:
        escritor.field("solicitud", "N", 10, 0)
        escritor.poly(puntos)
        escritor.record(1)
    return (
        base.with_suffix(".shp").read_bytes(),
        base.with_suffix(".shx").read_bytes(),
        base.with_suffix(".dbf").read_bytes(),
    )


def cabeceras_solicitante():
    return {
        "X-Interno": settings.interno_token,
        "X-Usuario-Id": "1",
        "X-Clase": "solicitante",
        "X-Puesto": "",
    }


def test_el_shapefile_se_guarda_en_archivos_y_en_la_solicitud(entorno, tmp_path):
    cliente, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = "borrador"
        fila.wkt = ""
        fila.superficie_ha = 0
        db.commit()
    shp, shx, dbf = piezas([[(0.0, 0.0), (0.0, 0.01), (0.01, 0.01), (0.01, 0.0), (0.0, 0.0)]], tmp_path)
    respuesta = cliente.post(
        "/interno/v1/solicitudes/1/shapefile",
        headers=cabeceras_solicitante(),
        files={
            "shp": ("predio.shp", shp, "application/octet-stream"),
            "shx": ("predio.shx", shx, "application/octet-stream"),
            "dbf": ("predio.dbf", dbf, "application/octet-stream"),
        },
    )
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["tiene_poligono"] and cuerpo["vertices"]
    assert float(cuerpo["superficie_ha"]) > 0
    carpeta = Path(settings.archivos_dir) / "solicitudes" / "1"
    for extension in (".shp", ".shx", ".dbf", ".prj"):
        assert (carpeta / f"predio{extension}").is_file()
    with Session() as db:
        fila = db.get(Solicitud, 1)
        assert fila.wkt.startswith("POLYGON") and fila.superficie_ha is not None
    descarga = cliente.get("/interno/v1/solicitudes/1/shapefile", headers=cabeceras_solicitante())
    assert descarga.status_code == 200 and descarga.headers["content-type"] == "application/zip"


def test_un_shapefile_con_varios_anillos_se_rechaza_sin_perder_datos(entorno, tmp_path):
    cliente, Session = entorno
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.estado = "borrador"
        fila.wkt = "POLIGONO PREVIO"
        db.commit()
    shp, shx, dbf = piezas([
        [(0.0, 0.0), (0.0, 0.02), (0.02, 0.02), (0.02, 0.0), (0.0, 0.0)],
        [(0.005, 0.005), (0.005, 0.01), (0.01, 0.01), (0.005, 0.005)],
    ], tmp_path)
    respuesta = cliente.post(
        "/interno/v1/solicitudes/1/shapefile",
        headers=cabeceras_solicitante(),
        files={
            "shp": ("predio.shp", shp, "application/octet-stream"),
            "shx": ("predio.shx", shx, "application/octet-stream"),
            "dbf": ("predio.dbf", dbf, "application/octet-stream"),
        },
    )
    assert respuesta.status_code == 422
    assert "anillo" in respuesta.json()["detail"]
    with Session() as db:
        assert db.get(Solicitud, 1).wkt == "POLIGONO PREVIO"
