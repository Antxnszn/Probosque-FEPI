"""Contrato firmado y compromisos por renglón.

Revision ID: 20261203_0015
Revises: 20261203_0014
"""
import sqlalchemy as sa
from alembic import op

revision = "20261203_0015"
down_revision = "20261203_0014"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "contrato_expediente",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False, unique=True),
        sa.Column("documento_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id"), nullable=False, unique=True),
        sa.Column("formalizado", sa.Boolean(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "compromiso",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contrato_id", sa.Integer(), sa.ForeignKey("contrato_expediente.id"), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("texto", sa.String(240), nullable=False),
        sa.Column("marcado", sa.Boolean(), nullable=False),
        sa.Column("documento_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id")),
        sa.Column("marcado_por", sa.Integer()),
    )


def downgrade():
    op.drop_table("compromiso")
    op.drop_table("contrato_expediente")
