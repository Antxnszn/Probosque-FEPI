"""Firma electrónica de quien solicita.

Revision ID: 20261208_0022
Revises: 20261204_0020
"""
import sqlalchemy as sa
from alembic import op

revision = "20261208_0022"
down_revision = "20261204_0020"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "firma_solicitante",
        sa.Column("cuenta_id", sa.Integer(), primary_key=True),
        sa.Column("codigo", sa.String(length=32), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("codigo", name="uq_firma_solicitante_codigo"),
    )
    op.add_column("solicitud", sa.Column("firma_codigo", sa.String(length=32), nullable=False, server_default=""))


def downgrade():
    op.drop_column("solicitud", "firma_codigo")
    op.drop_table("firma_solicitante")
