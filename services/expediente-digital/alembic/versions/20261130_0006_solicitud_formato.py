"""Cargo de la persona y grupos de la solicitud.

Revision ID: 20261130_0006
Revises: 20261125_0005
Create Date: 2026-11-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261130_0006"
down_revision: Union[str, None] = "20261125_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("persona_solicitud", sa.Column("cargo", sa.String(length=80), nullable=False, server_default=""))
    op.alter_column("solicitud", "grupo", type_=sa.String(length=240), existing_type=sa.String(length=80))


def downgrade() -> None:
    op.alter_column("solicitud", "grupo", type_=sa.String(length=80), existing_type=sa.String(length=240))
    op.drop_column("persona_solicitud", "cargo")
