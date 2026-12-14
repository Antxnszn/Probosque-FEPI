"""Add region_fire_loss_stats table for UMD/GLAD Tree Cover Loss Due to Fires v1.13

Revision ID: 0005_fire_loss_stats
Revises: 0004_raster_unique
Create Date: 2026-12-14 10:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_fire_loss_stats"
down_revision: Union[str, None] = "0004_raster_unique"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())

    if "region_fire_loss_stats" not in existing_tables:
        op.create_table(
            "region_fire_loss_stats",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("region_id", sa.String(length=10), sa.ForeignKey("geo_regions.inegi_code"), nullable=False),
            sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=False),
            sa.Column("year", sa.Integer(), nullable=False),
            sa.Column("canopy_threshold_pct", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("fire_loss_ha", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("non_fire_loss_ha", sa.Numeric(precision=14, scale=4), nullable=False, server_default="0"),
            sa.Column("total_gross_loss_ha", sa.Numeric(precision=14, scale=4), nullable=False, server_default="0"),
            sa.Column("collection_version", sa.String(length=50), nullable=False, server_default="v1.13"),
            sa.Column("processing_version", sa.String(length=50), nullable=False, server_default="v1.0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint(
                "region_id",
                "source_id",
                "year",
                "canopy_threshold_pct",
                "processing_version",
                name="uq_region_fire_loss_year_threshold_version",
            ),
        )
        op.create_index("idx_fire_loss_region_year", "region_fire_loss_stats", ["region_id", "year"], unique=False)
        op.create_index("ix_region_fire_loss_stats_region_id", "region_fire_loss_stats", ["region_id"], unique=False)
        op.create_index("ix_region_fire_loss_stats_source_id", "region_fire_loss_stats", ["source_id"], unique=False)
        op.create_index("ix_region_fire_loss_stats_year", "region_fire_loss_stats", ["year"], unique=False)


def downgrade() -> None:
    op.drop_table("region_fire_loss_stats")
