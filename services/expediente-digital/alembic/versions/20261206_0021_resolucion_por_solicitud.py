"""Marcador de compatibilidad para una revisión aplicada previamente.

La implementación excluida se conserva en alembic/revisiones_excluidas.
Algunas bases registran esta revisión con esquemas físicos distintos; no se
aplican ni se revierten sus operaciones históricas automáticamente.
"""

revision = "20261206_0021"
down_revision = "20261204_0020"
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
