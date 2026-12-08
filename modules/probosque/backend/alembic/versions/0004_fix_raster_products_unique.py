"""Deduplicate raster_products and enforce NULLS NOT DISTINCT uniqueness

Revision ID: 0004_raster_unique
Revises: 0003_loss_stats
Create Date: 2026-12-07 17:20:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_raster_unique"
down_revision: Union[str, None] = "0003_loss_stats"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Remove duplicate raster_products keeping the most recent produced_at per logical key
    op.execute(
        sa.text(
            """
            DELETE FROM raster_products rp
            USING (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY source_id, indicator, year, pair_year, region_scope, processing_version
                           ORDER BY produced_at DESC, id DESC
                       ) AS rn
                FROM raster_products
            ) dup
            WHERE rp.id = dup.id AND dup.rn > 1
            """
        )
    )

    # 2. Replace standard UNIQUE (where NULL != NULL) with PostgreSQL 15+ UNIQUE NULLS NOT DISTINCT
    op.execute(sa.text("ALTER TABLE raster_products DROP CONSTRAINT IF EXISTS uq_raster_product_unique"))
    op.execute(
        sa.text(
            """
            ALTER TABLE raster_products
            ADD CONSTRAINT uq_raster_product_unique
            UNIQUE NULLS NOT DISTINCT (source_id, indicator, year, pair_year, region_scope, processing_version)
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("ALTER TABLE raster_products DROP CONSTRAINT IF EXISTS uq_raster_product_unique"))
    op.execute(
        sa.text(
            """
            ALTER TABLE raster_products
            ADD CONSTRAINT uq_raster_product_unique
            UNIQUE (source_id, indicator, year, pair_year, region_scope, processing_version)
            """
        )
    )
