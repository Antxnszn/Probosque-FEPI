"""Conexiones de lectura: usar también un usuario PostgreSQL sin permisos de escritura."""
from contextlib import contextmanager
import psycopg


@contextmanager
def readonly_connection(dsn):
    if not dsn:
        raise ValueError("Defina AUDIT_DATABASE_URL con una cuenta de solo lectura")
    with psycopg.connect(dsn, autocommit=False) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        try:
            yield connection
        finally:
            connection.rollback()
