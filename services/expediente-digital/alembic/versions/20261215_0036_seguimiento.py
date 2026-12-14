"""Visitas del seguimiento y aviso de término.

Revision ID: 20261215_0036
Revises: 20261215_0035
"""
import sqlalchemy as sa
from alembic import op

revision = "20261215_0036"
down_revision = "20261215_0035"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columnas = {columna["name"] for columna in inspector.get_columns("solicitud")}
    if "aviso_termino" not in columnas:
        op.add_column("solicitud", sa.Column("aviso_termino", sa.Date()))
    if "visita_seguimiento" in set(inspector.get_table_names()):
        return
    op.create_table(
        "visita_seguimiento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("documento_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id"), nullable=False, unique=True),
        sa.Column("cierre", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade():
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    if "visita_seguimiento" in tablas:
        op.drop_table("visita_seguimiento")
    columnas = {columna["name"] for columna in sa.inspect(op.get_bind()).get_columns("solicitud")}
    if "aviso_termino" in columnas:
        op.drop_column("solicitud", "aviso_termino")
