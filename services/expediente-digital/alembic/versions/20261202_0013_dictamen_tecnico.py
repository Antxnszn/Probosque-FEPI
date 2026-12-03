"""Marca del dictamen técnico.

Revision ID: 20261202_0013
Revises: 20261202_0012
Create Date: 2026-12-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0013"
down_revision: Union[str, None] = "20261202_0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("solicitud", sa.Column("dictamen_tecnico", sa.String(length=20), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("solicitud", "dictamen_tecnico")
