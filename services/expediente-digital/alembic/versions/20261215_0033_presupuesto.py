"""Bolsa del ejercicio y sus movimientos.

Revision ID: 20261215_0033
Revises: 20261214_0032
"""
import sqlalchemy as sa
from alembic import op

revision = "20261215_0033"
down_revision = "20261214_0032"
branch_labels = None
depends_on = None


def _indice():
    op.create_index(
        "uq_bolsa_asignada",
        "movimiento_presupuesto",
        ["programa"],
        unique=True,
        postgresql_where=sa.text("tipo = 'bolsa_asignada'"),
    )


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "movimiento_presupuesto" not in inspector.get_table_names():
        op.create_table(
            "movimiento_presupuesto",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("programa", sa.String(length=8), nullable=False),
            sa.Column("tipo", sa.String(length=32), nullable=False),
            sa.Column("monto", sa.Integer(), nullable=False),
            sa.Column("fecha", sa.Date(), nullable=False),
            sa.Column("motivo", sa.Text(), nullable=False, server_default=""),
            sa.Column("acuerdo", sa.String(length=120), nullable=False, server_default=""),
            sa.Column("origen", sa.String(length=40), nullable=False, server_default=""),
            sa.Column("sesion", sa.String(length=120), nullable=False, server_default=""),
            sa.Column("detalle", sa.JSON(), nullable=True),
            sa.Column("usuario_id", sa.Integer(), nullable=False),
            sa.Column("creado_en", sa.DateTime(), nullable=False),
        )
        _indice()
        return
    indices = {indice["name"] for indice in inspector.get_indexes("movimiento_presupuesto")}
    if "uq_bolsa_asignada" not in indices:
        _indice()


def downgrade():
    op.drop_index("uq_bolsa_asignada", table_name="movimiento_presupuesto")
    op.drop_table("movimiento_presupuesto")
