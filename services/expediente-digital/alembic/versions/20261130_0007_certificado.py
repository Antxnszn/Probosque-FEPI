"""Sí o no del certificado, aparte del tipo.

Revision ID: 20261130_0007
Revises: 20261130_0006
Create Date: 2026-11-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261130_0007"
down_revision: Union[str, None] = "20261130_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("solicitud", sa.Column("tiene_certificado", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("UPDATE solicitud SET tiene_certificado = true WHERE btrim(tipo_certificado) <> ''")


def downgrade() -> None:
    op.drop_column("solicitud", "tiene_certificado")
