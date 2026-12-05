"""Corrección del informe final.

Revision ID: 20261204_0018
Revises: 20261204_0017
"""
import sqlalchemy as sa
from alembic import op

revision = "20261204_0018"
down_revision = "20261204_0017"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("solicitud", sa.Column("informe_correccion", sa.Text(), nullable=False, server_default=""))


def downgrade():
    op.drop_column("solicitud", "informe_correccion")
