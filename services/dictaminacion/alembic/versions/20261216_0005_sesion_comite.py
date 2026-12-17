"""Sesiones del Comité como acto persistido en Dictaminación.

Revision ID: 20261216_0005
Revises: 20261216_0004
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0005"
down_revision: Union[str, None] = "20261216_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sesion_comite",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("programa", sa.String(length=8), nullable=False),
        sa.Column("sesion", sa.String(length=120), nullable=False),
        sa.Column("acuerdo", sa.String(length=120), nullable=False),
        sa.Column("fecha", sa.String(length=40), nullable=False),
        sa.Column("asientos", sa.JSON()),
        sa.Column("evaluacion", sa.JSON()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("revertido_en", sa.DateTime()),
        sa.Column("actualizado_en", sa.DateTime()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("programa", "sesion", "acuerdo", name="uq_sesion_comite_acta"),
    )
    op.create_table(
        "sesion_comite_evento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sesion_id", sa.Integer(), sa.ForeignKey("sesion_comite.id"), nullable=False),
        sa.Column("programa", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("operacion_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("huella", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("datos", sa.JSON()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sesion_comite_evento")
    op.drop_table("sesion_comite")
