"""Propiedad del acto jurídico en Dictaminación.

Amplía el dictamen existente con la decisión, la revisión finalizada, la versión
monótona, la referencia documental y la bitácora idempotente.

Revision ID: 20261216_0003
Revises: 20261102_0002
Create Date: 2026-12-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261216_0003"
down_revision: Union[str, None] = "20261102_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNAS = (
    ("programa", sa.String(length=8)),
    ("marca", sa.String(length=20)),
    ("estado", sa.String(length=32)),
    ("criterio", sa.Text()),
    ("revision", sa.JSON()),
    ("emisor", sa.String(length=200)),
    ("estado_previo", sa.String(length=32)),
    ("dictamen_previo", sa.String(length=20)),
    ("revision_previa", sa.JSON()),
    ("documento_estado", sa.String(length=20)),
    ("documento_id", sa.Integer()),
    ("documento_ruta", sa.String(length=240)),
    ("documento_huella", sa.String(length=64)),
    ("origen", sa.String(length=20)),
    ("revertido_en", sa.DateTime()),
    ("actualizado_en", sa.DateTime()),
)


def upgrade() -> None:
    op.add_column(
        "dictamen_juridico",
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
    )
    for nombre, tipo in COLUMNAS:
        op.add_column("dictamen_juridico", sa.Column(nombre, tipo))
    op.create_table(
        "dictamen_juridico_evento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dictamen_id", sa.Integer(), sa.ForeignKey("dictamen_juridico.id"), nullable=False),
        sa.Column("solicitud_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("operacion_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("huella", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("datos", sa.JSON()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("dictamen_juridico_evento")
    for nombre, _tipo in reversed(COLUMNAS):
        op.drop_column("dictamen_juridico", nombre)
    op.drop_column("dictamen_juridico", "version")
