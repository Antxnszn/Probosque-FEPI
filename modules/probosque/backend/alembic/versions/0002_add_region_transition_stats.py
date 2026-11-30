"""Add region_transition_stats table for HU-VIS-12

Revision ID: 0002_transition_stats
Revises: 0001_initial_forest
Create Date: 2026-11-30 16:38:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_transition_stats"
down_revision: Union[str, None] = "0001_initial_forest"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())

    if "region_transition_stats" not in existing_tables:
        op.create_table(
            "region_transition_stats",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("region_id", sa.String(length=10), sa.ForeignKey("geo_regions.inegi_code"), nullable=False),
            sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=False),
            sa.Column("year_from", sa.Integer(), nullable=False),
            sa.Column("year_to", sa.Integer(), nullable=False),
            sa.Column("class_from", sa.Integer(), nullable=False),
            sa.Column("class_to", sa.Integer(), nullable=False),
            sa.Column("area_ha", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("valid_common_area_ha", sa.Numeric(precision=14, scale=4), nullable=False, server_default="0"),
            sa.Column("excluded_nodata_ha", sa.Numeric(precision=14, scale=4), nullable=False, server_default="0"),
            sa.Column("collection_version", sa.String(length=50), nullable=False, server_default="1.0"),
            sa.Column("processing_version", sa.String(length=50), nullable=False, server_default="v1.0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint(
                "region_id",
                "source_id",
                "year_from",
                "year_to",
                "class_from",
                "class_to",
                "processing_version",
                name="uq_region_transition_pair_version",
            ),
        )
        op.create_index(
            "idx_transition_region_years",
            "region_transition_stats",
            ["region_id", "year_from", "year_to"],
            unique=False,
        )
        op.create_index("ix_region_transition_stats_region_id", "region_transition_stats", ["region_id"], unique=False)
        op.create_index("ix_region_transition_stats_source_id", "region_transition_stats", ["source_id"], unique=False)
        op.create_index("ix_region_transition_stats_year_from", "region_transition_stats", ["year_from"], unique=False)
        op.create_index("ix_region_transition_stats_year_to", "region_transition_stats", ["year_to"], unique=False)


def downgrade() -> None:
    op.drop_table("region_transition_stats")
