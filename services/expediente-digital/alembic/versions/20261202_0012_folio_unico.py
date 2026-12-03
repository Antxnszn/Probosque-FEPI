"""El folio de recepción no se repite.

Revision ID: 20261202_0012
Revises: 20261202_0011
Create Date: 2026-12-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0012"
down_revision: Union[str, None] = "20261202_0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "uq_solicitud_folio",
        "solicitud",
        ["folio"],
        unique=True,
        postgresql_where=sa.text("folio <> ''"),
    )


def downgrade() -> None:
    op.drop_index("uq_solicitud_folio", table_name="solicitud")
