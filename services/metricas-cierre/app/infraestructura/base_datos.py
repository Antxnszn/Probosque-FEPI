from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.infraestructura.configuracion import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.sync_database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


def sesion():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
