"""Registro idempotente de la publicación de listas.

Revision ID: 20261216_0039
Revises: 20261216_0038
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0039"
down_revision: Union[str, None] = "20261216_0038"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "publicacion_operacion",
        sa.Column("operacion_id", sa.String(length=64), primary_key=True),
        sa.Column("respuesta", sa.Text(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("publicacion_operacion")
