"""Datos bancarios de la persona beneficiaria para la entrega del recurso.

Revision ID: 20261215_0034
Revises: 20261215_0033
"""
import sqlalchemy as sa
from alembic import op

revision = "20261215_0034"
down_revision = "20261215_0033"
branch_labels = None
depends_on = None


def upgrade():
    columnas = {columna["name"] for columna in sa.inspect(op.get_bind()).get_columns("solicitud")}
    if "datos_bancarios" not in columnas:
        op.add_column("solicitud", sa.Column("datos_bancarios", sa.JSON(), nullable=True))


def downgrade():
    columnas = {columna["name"] for columna in sa.inspect(op.get_bind()).get_columns("solicitud")}
    if "datos_bancarios" in columnas:
        op.drop_column("solicitud", "datos_bancarios")
