"""Registro independiente del informe técnico de visita.

Revision ID: 20261209_0027
Revises: 20261209_0026
"""
import sqlalchemy as sa
from alembic import op

revision = '20261209_0027'
down_revision = '20261209_0026'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('solicitud', sa.Column('informe_visita', sa.JSON(), nullable=True))


def downgrade():
    op.drop_column('solicitud', 'informe_visita')
