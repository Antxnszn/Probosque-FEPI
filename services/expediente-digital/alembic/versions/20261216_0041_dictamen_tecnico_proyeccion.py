"""Proyección del dictamen técnico en el expediente.

Revision ID: 20261216_0041
Revises: 20261216_0040
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0041"
down_revision: Union[str, None] = "20261216_0040"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "solicitud",
        sa.Column("dictamen_tecnico_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "dictamen_tecnico_proyeccion",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False),
        sa.Column("operacion_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("marca", sa.String(length=20), nullable=False),
        sa.Column("estado", sa.String(length=32), nullable=False),
        sa.Column("gabinete", sa.JSON()),
        sa.Column("superficie", sa.String(length=80), server_default=""),
        sa.Column("justificacion", sa.Text(), server_default=""),
        sa.Column("fundamentacion", sa.Text(), server_default=""),
        sa.Column("excepciones", sa.Text(), server_default=""),
        sa.Column("emisor", sa.String(length=200), server_default=""),
        sa.Column("responsable_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("documento_id", sa.Integer()),
        sa.Column("documento_ruta", sa.String(length=240), server_default=""),
        sa.Column("documento_huella", sa.String(length=64), server_default=""),
        sa.Column("estado_previo", sa.String(length=32), server_default=""),
        sa.Column("dictamen_previo", sa.String(length=20), server_default=""),
        sa.Column("validacion_previa", sa.JSON()),
        sa.Column("documento_previo", sa.JSON()),
        sa.Column("aplicado_en", sa.DateTime(), nullable=False),
        sa.Column("revertido_en", sa.DateTime()),
        sa.Column("reversion_operacion_id", sa.String(length=64), unique=True),
    )


def downgrade() -> None:
    op.drop_table("dictamen_tecnico_proyeccion")
    op.drop_column("solicitud", "dictamen_tecnico_version")
