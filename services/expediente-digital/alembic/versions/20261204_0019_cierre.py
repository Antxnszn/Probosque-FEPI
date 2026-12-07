"""Cierre del apoyo y quejas.

Revision ID: 20261204_0019
Revises: 20261204_0018
"""
import sqlalchemy as sa
from alembic import op

revision = "20261204_0019"
down_revision = "20261204_0018"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("solicitud", sa.Column("cierre_tipo", sa.String(20), nullable=False, server_default=""))
    op.create_table(
        "queja",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False),
        sa.Column("cuenta_id", sa.Integer(), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("respuesta", sa.Text(), nullable=False, server_default=""),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("creado_en", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("respondido_en", sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_table("queja")
    op.drop_column("solicitud", "cierre_tipo")
