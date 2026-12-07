"""Datos técnicos de la sección III del FO-PB-501.

Revision ID: 20261130_0008
Revises: 20261130_0007
Create Date: 2026-11-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261130_0008"
down_revision: Union[str, None] = "20261130_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "solicitud",
        sa.Column("datos_tecnicos", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
    )


def downgrade() -> None:
    op.drop_column("solicitud", "datos_tecnicos")
