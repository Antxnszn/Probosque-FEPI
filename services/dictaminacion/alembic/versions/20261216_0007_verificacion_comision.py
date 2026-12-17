"""Verificación de la Comisión de Verificación Técnica del FIPASAHEM.

Revision ID: 20261216_0007
Revises: 20261216_0006
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0007"
down_revision: Union[str, None] = "20261216_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "verificacion_comision",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), nullable=False),
        sa.Column("programa", sa.String(length=8), nullable=False),
        sa.Column("visita", sa.String(length=120), nullable=False),
        sa.Column("acuerdo", sa.String(length=120), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("puntaje", sa.Integer(), nullable=False),
        sa.Column("aval", sa.Boolean(), nullable=False),
        sa.Column("integrantes", sa.JSON()),
        sa.Column("anexo", sa.JSON()),
        sa.Column("observaciones", sa.Text(), nullable=False, server_default=""),
        sa.Column("irregularidades", sa.JSON()),
        sa.Column("referencia_documental", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("emisor", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("vigente", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("estado_previo", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("dictamen_juridico", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("dictamen_tecnico", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("puntaje_tecnico", sa.Integer()),
        sa.Column("revertido_en", sa.DateTime()),
        sa.Column("actualizado_en", sa.DateTime()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("solicitud_id", "visita", "acuerdo", name="uq_verificacion_comision_acto"),
    )
    op.create_index(
        "ix_verificacion_comision_solicitud_id", "verificacion_comision", ["solicitud_id"]
    )
    op.create_table(
        "verificacion_comision_evento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("verificacion_id", sa.Integer(), sa.ForeignKey("verificacion_comision.id"), nullable=False),
        sa.Column("solicitud_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("operacion_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("huella", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("datos", sa.JSON()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("verificacion_comision_evento")
    op.drop_index("ix_verificacion_comision_solicitud_id", table_name="verificacion_comision")
    op.drop_table("verificacion_comision")
