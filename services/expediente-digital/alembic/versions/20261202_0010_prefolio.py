"""Prefolio y fecha de entrega de la solicitud.

Revision ID: 20261202_0010
Revises: 20261130_0009
Create Date: 2026-12-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0010"
down_revision: Union[str, None] = "20261130_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("solicitud", sa.Column("prefolio", sa.String(length=40), nullable=False, server_default=""))
    op.add_column("solicitud", sa.Column("entregado_en", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("solicitud", "entregado_en")
    op.drop_column("solicitud", "prefolio")
