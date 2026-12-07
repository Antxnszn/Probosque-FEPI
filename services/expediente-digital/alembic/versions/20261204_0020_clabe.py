"""CLABE del contrato.

Revision ID: 20261204_0020
Revises: 20261204_0019
"""
import sqlalchemy as sa
from alembic import op

revision = "20261204_0020"
down_revision = "20261204_0019"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("contrato_expediente", sa.Column("clabe", sa.String(18), nullable=False, server_default=""))


def downgrade():
    op.drop_column("contrato_expediente", "clabe")
