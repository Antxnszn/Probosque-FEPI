"""Oficio de solicitud de pago y aviso de la ministración.

Revision ID: 20261215_0035
Revises: 20261215_0034
"""
import sqlalchemy as sa
from alembic import op

revision = "20261215_0035"
down_revision = "20261215_0034"
branch_labels = None
depends_on = None


def upgrade():
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    if "pedido_pago" in tablas:
        return
    op.create_table(
        "pedido_pago",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("porcentaje", sa.Integer(), nullable=False),
        sa.Column("monto", sa.String(80), nullable=False),
        sa.Column("medio", sa.String(32), nullable=False),
        sa.Column("estado", sa.String(24), nullable=False),
        sa.Column("oficio_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id"), nullable=False),
        sa.Column("comprobante_id", sa.Integer(), sa.ForeignKey("documento_solicitud.id")),
        sa.Column("fecha_aviso", sa.Date()),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("turno_usuario_id", sa.Integer()),
        sa.Column("aviso_usuario_id", sa.Integer()),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("solicitud_id", "orden", name="uq_pedido_solicitud_orden"),
    )


def downgrade():
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    if "pedido_pago" in tablas:
        op.drop_table("pedido_pago")
