"""Resultado de la visita de cierre y el caso de reintegro.

Revision ID: 20261215_0037
Revises: 20261215_0036
"""
import sqlalchemy as sa
from alembic import op

revision = "20261215_0037"
down_revision = "20261215_0036"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columnas = {columna["name"] for columna in inspector.get_columns("visita_seguimiento")}
    if "resultado" not in columnas:
        op.add_column("visita_seguimiento", sa.Column("resultado", sa.String(24), nullable=False, server_default=""))
    if "superficie_acreditada" not in columnas:
        op.add_column("visita_seguimiento", sa.Column("superficie_acreditada", sa.Float()))
    if "reintegro_caso" in set(inspector.get_table_names()):
        return
    op.create_table(
        "reintegro_caso",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("solicitud_id", sa.Integer(), sa.ForeignKey("solicitud.id"), nullable=False, unique=True),
        sa.Column("visita_id", sa.Integer(), sa.ForeignKey("visita_seguimiento.id"), nullable=False),
        sa.Column("causa", sa.String(32), nullable=False),
        sa.Column("superficie_acreditada", sa.Float()),
        sa.Column("monto", sa.String(80), nullable=False),
        sa.Column("acuerdo", sa.String(120), nullable=False, server_default=""),
        sa.Column("fecha_acuerdo", sa.Date()),
        sa.Column("acuerdo_usuario_id", sa.Integer()),
        sa.Column("banco", sa.String(80), nullable=False, server_default=""),
        sa.Column("clabe", sa.String(18), nullable=False, server_default=""),
        sa.Column("aviso_en", sa.Date()),
        sa.Column("aviso_usuario_id", sa.Integer()),
        sa.Column("deposito_en", sa.Date()),
        sa.Column("deposito_usuario_id", sa.Integer()),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("creado_en", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("reintegro_caso")
    op.drop_column("visita_seguimiento", "superficie_acreditada")
    op.drop_column("visita_seguimiento", "resultado")
