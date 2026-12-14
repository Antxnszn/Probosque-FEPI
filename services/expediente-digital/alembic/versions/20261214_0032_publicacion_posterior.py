"""Conserva la resolución vigente y permite otra cuando el comité publica de nuevo.

Revision ID: 20261214_0032
Revises: 20261213_0031
"""
import sqlalchemy as sa
from alembic import op

revision = "20261214_0032"
down_revision = "20261213_0031"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columnas = {columna["name"] for columna in inspector.get_columns("resolucion_comite")}
    if "vigente" not in columnas:
        op.add_column("resolucion_comite", sa.Column("vigente", sa.Boolean(), nullable=False, server_default=sa.true()))
    for restriccion in inspector.get_unique_constraints("resolucion_comite"):
        if restriccion.get("column_names") == ["solicitud_id"]:
            op.drop_constraint(restriccion["name"], "resolucion_comite", type_="unique")
    indices = {indice["name"] for indice in inspector.get_indexes("resolucion_comite")}
    if "uq_resolucion_vigente" not in indices:
        op.create_index(
            "uq_resolucion_vigente",
            "resolucion_comite",
            ["solicitud_id"],
            unique=True,
            postgresql_where=sa.text("vigente"),
        )


def downgrade():
    op.drop_index("uq_resolucion_vigente", table_name="resolucion_comite")
    op.create_unique_constraint("resolucion_comite_solicitud_id_key", "resolucion_comite", ["solicitud_id"])
    op.drop_column("resolucion_comite", "vigente")
