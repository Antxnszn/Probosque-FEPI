"""Aviso de una entrega ya realizada.

Revision ID: 20261204_0016
Revises: 20261203_0015
"""
import sqlalchemy as sa
from alembic import op

revision = "20261204_0016"
down_revision = "20261203_0015"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "entrega_aviso",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("tipo", sa.String(120), nullable=False),
        sa.Column("monto", sa.String(80), nullable=False),
        sa.Column("documento_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id"), nullable=False, unique=True),
        sa.Column("confirmada", sa.Boolean(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("entrega_aviso")
