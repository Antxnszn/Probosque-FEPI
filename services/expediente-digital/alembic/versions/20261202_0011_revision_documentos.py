"""Revisión de cada documento y título legible del archivo.

Revision ID: 20261202_0011
Revises: 20261202_0010
Create Date: 2026-12-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0011"
down_revision: Union[str, None] = "20261202_0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("solicitud", sa.Column("revision_delegacion", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("solicitud", sa.Column("revision_juridica", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("documento_solicitud", sa.Column("titulo", sa.String(length=240), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("documento_solicitud", "titulo")
    op.drop_column("solicitud", "revision_juridica")
    op.drop_column("solicitud", "revision_delegacion")
