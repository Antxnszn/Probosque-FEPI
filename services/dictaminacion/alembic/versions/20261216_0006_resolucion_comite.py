"""Resoluciones del Comité como actos persistidos en Dictaminación.

Revision ID: 20261216_0006
Revises: 20261216_0005
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0006"
down_revision: Union[str, None] = "20261216_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "resolucion_comite",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), nullable=False),
        sa.Column("programa", sa.String(length=8), nullable=False),
        sa.Column("resultado", sa.String(length=24), nullable=False),
        sa.Column("sesion", sa.String(length=120), nullable=False),
        sa.Column("acuerdo", sa.String(length=120), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=False, server_default=""),
        sa.Column("observaciones", sa.Text(), nullable=False, server_default=""),
        sa.Column("emisor", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("vigente", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("estado_previo", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("dictamen_juridico", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("dictamen_tecnico", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("origen", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("revertido_en", sa.DateTime()),
        sa.Column("actualizado_en", sa.DateTime()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("solicitud_id", "sesion", "acuerdo", name="uq_resolucion_comite_acto"),
    )
    op.create_index("ix_resolucion_comite_solicitud", "resolucion_comite", ["solicitud_id"])
    op.create_table(
        "resolucion_comite_evento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("resolucion_id", sa.Integer(), sa.ForeignKey("resolucion_comite.id"), nullable=False),
        sa.Column("solicitud_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("operacion_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("huella", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("datos", sa.JSON()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "publicacion_resolucion",
        sa.Column("operacion_id", sa.String(length=64), primary_key=True),
        sa.Column("huella", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("programa", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("sesion", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("acuerdo", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("respuesta", sa.Text(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("publicacion_resolucion")
    op.drop_table("resolucion_comite_evento")
    op.drop_index("ix_resolucion_comite_solicitud", table_name="resolucion_comite")
    op.drop_table("resolucion_comite")
