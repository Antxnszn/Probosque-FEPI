"""Garantiza una sola cuenta de arranque incluso con solicitudes concurrentes."""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0004"
down_revision = "20261102_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_cuenta_arranque", "cuenta", ["puesto"], unique=True,
        postgresql_where=sa.text("clase = 'personal' AND puesto = 'super_admin'"),
        sqlite_where=sa.text("clase = 'personal' AND puesto = 'super_admin'"),
    )


def downgrade() -> None:
    op.drop_index("uq_cuenta_arranque", table_name="cuenta")
