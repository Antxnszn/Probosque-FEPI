"""Initial Forest Viewer 6-table schema baseline

Revision ID: 0001_initial_forest
Revises: None
Create Date: 2026-11-30 16:25:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_forest"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())

    if "geo_regions" not in existing_tables:
        op.create_table(
            "geo_regions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("inegi_code", sa.String(length=10), nullable=False),
            sa.Column("cve_mun", sa.String(length=10), nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("type", sa.String(length=20), nullable=False, server_default="municipality"),
            sa.Column("parent_code", sa.String(length=10), nullable=True),
            sa.Column("boundary_version", sa.String(length=50), nullable=False, server_default="INEGI-MG-2023"),
            sa.Column("area_ha_official", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("center", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("geom_geojson", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_geo_regions_inegi_code", "geo_regions", ["inegi_code"], unique=True)
        op.create_index("ix_geo_regions_name", "geo_regions", ["name"], unique=False)

    if "data_sources" not in existing_tables:
        op.create_table(
            "data_sources",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("key", sa.String(length=50), nullable=False),
            sa.Column("provider", sa.String(length=255), nullable=False),
            sa.Column("product", sa.String(length=255), nullable=False),
            sa.Column("collection_version", sa.String(length=50), nullable=False),
            sa.Column("asset_id", sa.String(length=255), nullable=False),
            sa.Column("first_year", sa.Integer(), nullable=False),
            sa.Column("last_year", sa.Integer(), nullable=False),
            sa.Column("resolution_m", sa.Numeric(precision=8, scale=2), nullable=False),
            sa.Column("license", sa.String(length=50), nullable=False),
            sa.Column("citation", sa.Text(), nullable=False),
            sa.Column("methodology_url", sa.Text(), nullable=True),
            sa.Column("ingest_status", sa.String(length=50), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_data_sources_key", "data_sources", ["key"], unique=True)

    if "land_cover_classes" not in existing_tables:
        op.create_table(
            "land_cover_classes",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=False),
            sa.Column("class_code", sa.Integer(), nullable=False),
            sa.Column("name_es", sa.String(length=150), nullable=False),
            sa.Column("name_en", sa.String(length=150), nullable=False),
            sa.Column("hex_color", sa.String(length=10), nullable=False),
            sa.Column("level", sa.Integer(), nullable=False),
            sa.Column("parent_class_code", sa.Integer(), nullable=True),
            sa.Column("forest_grouping_version", sa.String(length=50), nullable=False),
            sa.Column("is_forest", sa.Boolean(), nullable=False),
            sa.Column("is_native_forest", sa.Boolean(), nullable=False),
            sa.Column("is_forest_approved", sa.Boolean(), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.UniqueConstraint("source_id", "class_code", "forest_grouping_version", name="uq_source_class_version"),
        )
        op.create_index("idx_class_code", "land_cover_classes", ["class_code"], unique=False)
        op.create_index("ix_land_cover_classes_source_id", "land_cover_classes", ["source_id"], unique=False)

    if "raster_products" not in existing_tables:
        op.create_table(
            "raster_products",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=False),
            sa.Column("indicator", sa.String(length=50), nullable=False),
            sa.Column("year", sa.Integer(), nullable=False),
            sa.Column("pair_year", sa.Integer(), nullable=True),
            sa.Column("region_scope", sa.String(length=50), nullable=False),
            sa.Column("processing_version", sa.String(length=50), nullable=False),
            sa.Column("tile_strategy", sa.String(length=50), nullable=False),
            sa.Column("tile_url_template", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=50), nullable=False),
            sa.Column("valid_pixel_fraction", sa.Numeric(precision=6, scale=4), nullable=True),
            sa.Column("produced_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("extra_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.UniqueConstraint(
                "source_id", "indicator", "year", "pair_year", "region_scope", "processing_version",
                name="uq_raster_product_unique",
            ),
        )
        op.create_index("idx_raster_indicator_year", "raster_products", ["indicator", "year", "region_scope"], unique=False)
        op.create_index("ix_raster_products_source_id", "raster_products", ["source_id"], unique=False)

    if "region_year_stats" not in existing_tables:
        op.create_table(
            "region_year_stats",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("region_id", sa.String(length=10), sa.ForeignKey("geo_regions.inegi_code"), nullable=False),
            sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=False),
            sa.Column("year", sa.Integer(), nullable=False),
            sa.Column("class_code", sa.Integer(), nullable=False),
            sa.Column("area_ha", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("valid_area_ha", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("nodata_area_ha", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("classified_area_ha", sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column("boundary_version", sa.String(length=50), nullable=False),
            sa.Column("collection_version", sa.String(length=50), nullable=False),
            sa.Column("processing_version", sa.String(length=50), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint(
                "region_id", "source_id", "year", "class_code", "processing_version",
                name="uq_region_year_class_version",
            ),
        )
        op.create_index("idx_region_year", "region_year_stats", ["region_id", "year"], unique=False)
        op.create_index("ix_region_year_stats_region_id", "region_year_stats", ["region_id"], unique=False)
        op.create_index("ix_region_year_stats_source_id", "region_year_stats", ["source_id"], unique=False)
        op.create_index("ix_region_year_stats_year", "region_year_stats", ["year"], unique=False)

    if "processing_runs" not in existing_tables:
        op.create_table(
            "processing_runs",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("job_name", sa.String(length=100), nullable=False),
            sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=True),
            sa.Column("region_id", sa.String(length=10), nullable=True),
            sa.Column("parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("status", sa.String(length=50), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("output_version", sa.String(length=50), nullable=False),
            sa.Column("counts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("error_detail", sa.Text(), nullable=True),
            sa.Column("source_asset_hash", sa.String(length=100), nullable=True),
        )
        op.create_index("ix_processing_runs_job_name", "processing_runs", ["job_name"], unique=False)


def downgrade() -> None:
    op.drop_table("processing_runs")
    op.drop_table("region_year_stats")
    op.drop_table("raster_products")
    op.drop_table("land_cover_classes")
    op.drop_table("data_sources")
    op.drop_table("geo_regions")
