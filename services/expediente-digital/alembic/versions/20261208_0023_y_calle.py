"""Segunda calle del domicilio en el FO-PB-502.

Revision ID: 20261208_0023
Revises: 20261208_0022
"""
import sqlalchemy as sa
from alembic import op

revision = "20261208_0023"
down_revision = "20261208_0022"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("persona_solicitud", sa.Column("y_calle", sa.String(length=160), nullable=False, server_default=""))


def downgrade():
    op.drop_column("persona_solicitud", "y_calle")
