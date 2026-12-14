"""Validación informativa de la superficie.

Revision ID: 20261209_0024
Revises: 20261208_0023
"""
import sqlalchemy as sa
from alembic import op

revision = "20261209_0024"
down_revision = "20261208_0023"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("solicitud", sa.Column("validacion_superficie", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("solicitud", "validacion_superficie")
