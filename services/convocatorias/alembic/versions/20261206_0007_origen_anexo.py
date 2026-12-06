"""Conserva por separado los resultados del comité y de Convocatorias."""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0007"
down_revision = "20261129_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("anexo", sa.Column("origen", sa.String(length=20), nullable=False, server_default="convocatorias"))
    op.execute("UPDATE anexo SET origen = 'comite' WHERE tipo = 'resultado'")


def downgrade() -> None:
    op.drop_column("anexo", "origen")
