"""La bolsa asignada es única por programa y ejercicio fiscal.

La restricción anterior ``uq_bolsa_asignada`` cubría solo ``programa``, de modo
que un segundo ejercicio no podía registrar su propia bolsa. Se conserva la
unicidad por programa para los registros sin ejercicio clasificado.

Revision ID: 20261216_0044
Revises: 20261216_0043
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0044"
down_revision: Union[str, None] = "20261216_0043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CONDICION = sa.text("tipo = 'bolsa_asignada' AND ejercicio IS NOT NULL")
SIN_EJERCICIO = sa.text("tipo = 'bolsa_asignada' AND ejercicio IS NULL")


def upgrade() -> None:
    op.drop_index("uq_bolsa_asignada", table_name="movimiento_presupuesto")
    op.create_index(
        "uq_bolsa_asignada_ejercicio", "movimiento_presupuesto", ["programa", "ejercicio"],
        unique=True, postgresql_where=CONDICION, sqlite_where=CONDICION,
    )
    op.create_index(
        "uq_bolsa_asignada_sin_ejercicio", "movimiento_presupuesto", ["programa"],
        unique=True, postgresql_where=SIN_EJERCICIO, sqlite_where=SIN_EJERCICIO,
    )


def downgrade() -> None:
    op.drop_index("uq_bolsa_asignada_sin_ejercicio", table_name="movimiento_presupuesto")
    op.drop_index("uq_bolsa_asignada_ejercicio", table_name="movimiento_presupuesto")
    op.create_index(
        "uq_bolsa_asignada", "movimiento_presupuesto", ["programa"], unique=True,
        postgresql_where=sa.text("tipo = 'bolsa_asignada'"),
        sqlite_where=sa.text("tipo = 'bolsa_asignada'"),
    )
