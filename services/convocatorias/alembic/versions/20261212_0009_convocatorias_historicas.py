"""Retira la unicidad global del programa sin modificar convocatorias.

Revision ID: 20261212_0009
Revises: 20261208_0008
"""
from alembic import op

revision = "20261212_0009"
down_revision = "20261208_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE convocatoria_programa "
        "DROP CONSTRAINT IF EXISTS uq_programa_una_convocatoria"
    )


def downgrade() -> None:
    pass
