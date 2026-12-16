"""Estado persistente de la publicación de listas.

Revision ID: 20261216_0005
Revises: 20261206_0004
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0005"
down_revision: Union[str, None] = "20261206_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "operacion_publicacion",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("huella", sa.String(length=64), nullable=False),
        sa.Column("convocatoria_id", sa.Integer(), nullable=False),
        sa.Column("programa", sa.String(length=8), nullable=False),
        sa.Column("estado", sa.String(length=30), nullable=False),
        sa.Column("cuerpo", sa.Text(), nullable=False),
        sa.Column("respuesta_expediente", sa.Text(), nullable=False),
        sa.Column("respuesta", sa.Text(), nullable=False),
        sa.Column("intentos", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("huella", name="uq_operacion_publicacion_huella"),
    )


def downgrade() -> None:
    op.drop_table("operacion_publicacion")
