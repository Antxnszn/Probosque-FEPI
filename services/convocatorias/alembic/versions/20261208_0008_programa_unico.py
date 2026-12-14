"""Un programa solo puede pertenecer a una convocatoria."""

from alembic import op

revision = "20261208_0008"
down_revision = "20261206_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_programa_una_convocatoria", "convocatoria_programa", ["programa"])


def downgrade() -> None:
    op.drop_constraint("uq_programa_una_convocatoria", "convocatoria_programa", type_="unique")
