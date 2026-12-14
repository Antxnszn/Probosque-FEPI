"""Resolución por solicitud.

Revision ID: 20261206_0021
Revises: 20261204_0020
"""
import sqlalchemy as sa
from alembic import op

revision = "20261206_0021"
down_revision = "20261204_0020"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "solicitud",
        sa.Column("resolucion_solicitud_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "solicitud_resolucion_solicitud_id_fkey",
        "solicitud",
        "resolucion_comite",
        ["resolucion_solicitud_id"],
        ["id"],
    )


def downgrade():
    op.drop_constraint(
        "solicitud_resolucion_solicitud_id_fkey",
        "solicitud",
        type_="foreignkey",
    )
    op.drop_column("solicitud", "resolucion_solicitud_id")
