"""Base de pruebas: PostgreSQL en producción, SQLite en memoria de archivo para el acto."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.infraestructura.base_datos import Base, sesion
from app.main import app


@pytest.fixture
def motor(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'actos.sqlite'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def sesiones(motor):
    return sessionmaker(bind=motor)


@pytest.fixture
def db(sesiones):
    with sesiones() as actual:
        yield actual


@pytest.fixture
def cliente(sesiones):
    def sesion_prueba():
        with sesiones() as actual:
            yield actual

    app.dependency_overrides[sesion] = sesion_prueba
    with TestClient(app) as actual:
        yield actual
    app.dependency_overrides.clear()
