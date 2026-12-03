"""Documento de reglas de negocio de la convocatoria.

Revision ID: 20261129_0006
Revises: 20261123_0005
Create Date: 2026-11-29

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261129_0006"
down_revision: Union[str, None] = "20261123_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("convocatoria", sa.Column("ruta_reglas", sa.String(length=400), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("convocatoria", "ruta_reglas")
