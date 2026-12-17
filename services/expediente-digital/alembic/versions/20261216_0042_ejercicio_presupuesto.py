"""Dimensión de ejercicio fiscal, fuente e idempotencia del libro presupuestal.

Clasifica en 2026 los movimientos cuya fecha cae dentro del único libro con
referencias observadas (PARTIDAS_2026). Los movimientos con fecha fuera de ese
rango quedan sin ejercicio y se listan en la tabla de revisión para decisión
institucional: no se les asigna un año por el reloj del servidor.

Revision ID: 20261216_0042
Revises: 20261216_0041
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0042"
down_revision: Union[str, None] = "20261216_0041"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("movimiento_presupuesto", sa.Column("ejercicio", sa.Integer(), nullable=True))
    op.add_column(
        "movimiento_presupuesto",
        sa.Column("fuente", sa.String(length=20), nullable=False, server_default=""),
    )
    op.add_column("movimiento_presupuesto", sa.Column("operacion_id", sa.String(length=64), nullable=True))
    op.create_index(
        "ix_movimiento_presupuesto_ejercicio", "movimiento_presupuesto", ["ejercicio"]
    )
    op.create_index(
        "ix_movimiento_presupuesto_ejercicio_programa",
        "movimiento_presupuesto",
        ["ejercicio", "programa"],
    )
    op.create_index(
        "uq_movimiento_presupuesto_operacion",
        "movimiento_presupuesto",
        ["operacion_id"],
        unique=True,
    )
    op.create_table(
        "movimiento_presupuesto_revision",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "movimiento_id",
            sa.Integer(),
            sa.ForeignKey("movimiento_presupuesto.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("motivo", sa.String(length=240), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )
    # La fuente conocida de las aportaciones históricas es su origen registrado.
    op.execute("UPDATE movimiento_presupuesto SET fuente = origen WHERE origen <> ''")
    # Único libro con referencias observadas: 2026.
    op.execute(
        "UPDATE movimiento_presupuesto SET ejercicio = 2026 "
        "WHERE fecha >= '2026-01-01' AND fecha < '2027-01-01'"
    )
    op.execute(
        "INSERT INTO movimiento_presupuesto_revision (movimiento_id, motivo, creado_en) "
        "SELECT id, 'La fecha no acredita el ejercicio 2026 del libro vigente', CURRENT_TIMESTAMP "
        "FROM movimiento_presupuesto WHERE ejercicio IS NULL"
    )


def downgrade() -> None:
    op.drop_table("movimiento_presupuesto_revision")
    op.drop_index("uq_movimiento_presupuesto_operacion", table_name="movimiento_presupuesto")
    op.drop_index("ix_movimiento_presupuesto_ejercicio_programa", table_name="movimiento_presupuesto")
    op.drop_index("ix_movimiento_presupuesto_ejercicio", table_name="movimiento_presupuesto")
    op.drop_column("movimiento_presupuesto", "operacion_id")
    op.drop_column("movimiento_presupuesto", "fuente")
    op.drop_column("movimiento_presupuesto", "ejercicio")
