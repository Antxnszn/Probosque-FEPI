"""Medición de las minutas de seguimiento.

Revision ID: 20261216_0038
Revises: 20261215_0037
"""
import sqlalchemy as sa
from alembic import op

revision = "20261216_0038"
down_revision = "20261215_0037"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columnas = {columna["name"] for columna in inspector.get_columns("visita_seguimiento")}
    if "medicion" not in columnas:
        op.add_column("visita_seguimiento", sa.Column("medicion", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("visita_seguimiento", "medicion")
