"""Proyección de las resoluciones del Comité propiedad de Dictaminación.

Añade la referencia al acto confirmado y su versión. Las filas históricas
conservan ``acto_id`` nulo: no se inventan actos para el histórico.

Revision ID: 20261216_0043
Revises: 20261216_0042
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0043"
down_revision: Union[str, None] = "20261216_0042"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("resolucion_comite", sa.Column("acto_id", sa.Integer(), nullable=True))
    op.add_column(
        "resolucion_comite",
        sa.Column("version_acto", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "resolucion_comite",
        sa.Column("origen_acto", sa.String(length=20), nullable=False, server_default=""),
    )
    op.create_index(
        "uq_resolucion_comite_acto", "resolucion_comite", ["acto_id"], unique=True
    )


def downgrade() -> None:
    op.drop_index("uq_resolucion_comite_acto", table_name="resolucion_comite")
    op.drop_column("resolucion_comite", "origen_acto")
    op.drop_column("resolucion_comite", "version_acto")
    op.drop_column("resolucion_comite", "acto_id")
