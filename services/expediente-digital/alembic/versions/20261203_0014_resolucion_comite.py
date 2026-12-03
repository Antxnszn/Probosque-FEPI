"""Resolución del Comité.

Revision ID: 20261203_0014
Revises: 20261202_0013
"""
import sqlalchemy as sa
from alembic import op

revision = "20261203_0014"
down_revision = "20261202_0013"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "resolucion_comite",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False, unique=True),
        sa.Column("documento_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id"), nullable=False, unique=True),
        sa.Column("resultado", sa.String(24), nullable=False),
        sa.Column("sesion", sa.String(120), nullable=False),
        sa.Column("acuerdo", sa.String(120), nullable=False),
        sa.Column("fecha_resolucion", sa.Date(), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=False),
        sa.Column("observaciones", sa.Text(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("resolucion_comite")
