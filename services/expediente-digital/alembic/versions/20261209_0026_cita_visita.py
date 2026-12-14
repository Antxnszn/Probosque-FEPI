"""Metadatos y antecedentes de programación de visita.

Revision ID: 20261209_0026
Revises: 20261209_0025
"""
import sqlalchemy as sa
from alembic import op

revision = '20261209_0026'
down_revision = '20261209_0025'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('solicitud', sa.Column('cita_visita', sa.JSON(), nullable=True))


def downgrade():
    op.drop_column('solicitud', 'cita_visita')
