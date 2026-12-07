"""Marca del dictamen jurídico en la solicitud.

Revision ID: 20261130_0009
Revises: 20261130_0008
Create Date: 2026-11-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261130_0009"
down_revision: Union[str, None] = "20261130_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "solicitud",
        sa.Column("dictamen_juridico", sa.String(length=20), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("solicitud", "dictamen_juridico")
