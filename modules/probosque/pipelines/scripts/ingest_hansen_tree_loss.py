"""
Probosque Multitemporal Forest Viewer — Hansen GFC v1.13 Gross Tree Cover Loss Pipeline (HU-VIS-09, HU-VIS-16)
Supports authenticated Google Earth Engine extraction (`UMD/hansen/global_forest_change_2025_v1_13`,
canopy cover threshold >= 30% in reference year 2000, lossyear 10..25 -> 2010..2025) as well as
offline JSON import (`--from-json`). Never fabricates synthetic loss statistics when credentials are absent.
"""

import argparse
from datetime import datetime, timezone
import json
import pathlib
import sys
from typing import Any, Dict, List, Optional
import yaml

from sqlalchemy.dialects.postgresql import insert

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.database import SyncSessionLocal
from app.models.forest import DataSource, GeoRegion, ProcessingRun, RasterProduct, RegionLossStat

YEARS = list(range(2010, 2026))
CANOPY_THRESHOLD_PCT = 30
PROCESSING_VERSION = "hansen-gfc-v1.13-t30"


def ensure_hansen_datasource(session) -> DataSource:
    ds = session.query(DataSource).filter_by(key="hansen_gfc").first()
    if ds:
        return ds

    cfg_path = BASE_DIR / "pipelines" / "configs" / "data_sources.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["sources"]["hansen_gfc"]
    ds = DataSource(
        key="hansen_gfc",
        provider=cfg["provider"],
        product=cfg["product"],
        collection_version=cfg["collection_version"],
        asset_id=cfg["asset_id"],
        first_year=cfg["first_year"],
        last_year=cfg["last_year"],
        resolution_m=cfg["resolution_m"],
        license=cfg["license"],
        citation=cfg["citation"],
        methodology_url=cfg.get("methodology_url"),
        ingest_status="pending_ingest",
    )
    session.add(ds)
    session.flush()
    return ds


def ingest_from_json_file(session, ds: DataSource, json_path: pathlib.Path) -> int:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    rows: List[Dict[str, Any]] = []

    for item in payload.get("records", []):
        year_val = int(item["year"])
        if year_val < 2010 or year_val > 2025:
            continue
        rows.append(
            {
                "region_id": str(item["region_id"]),
                "source_id": ds.id,
                "year": year_val,
                "canopy_threshold_pct": int(item.get("canopy_threshold_pct", CANOPY_THRESHOLD_PCT)),
                "gross_loss_ha": round(float(item["gross_loss_ha"]), 4),
                "treecover_2000_ha": (
                    round(float(item["treecover_2000_ha"]), 4)
                    if item.get("treecover_2000_ha") is not None
                    else None
                ),
                "collection_version": "v1.13",
                "processing_version": PROCESSING_VERSION,
                "created_at": now,
            }
        )

    if rows:
        stmt = insert(RegionLossStat).values(rows)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_region_loss_year_threshold_version",
            set_={
                "gross_loss_ha": stmt.excluded.gross_loss_ha,
                "treecover_2000_ha": stmt.excluded.treecover_2000_ha,
                "created_at": stmt.excluded.created_at,
            },
        )
        session.execute(stmt)
        ds.ingest_status = "ready"

    tile_url = payload.get("tile_url_template")
    if tile_url:
        for yr in YEARS:
            r_stmt = insert(RasterProduct).values(
                source_id=ds.id,
                indicator="tree_cover_loss",
                year=yr,
                region_scope="15",
                processing_version=PROCESSING_VERSION,
                tile_strategy="xyz",
                tile_url_template=tile_url,
                status="ready",
                produced_at=now,
            )
            r_stmt = r_stmt.on_conflict_do_update(
                constraint="uq_raster_product_unique",
                set_={
                    "tile_url_template": r_stmt.excluded.tile_url_template,
                    "status": "ready",
                    "produced_at": now,
                },
            )
            session.execute(r_stmt)

    return len(rows)


def ingest_from_earth_engine(session, ds: DataSource) -> int:
    import ee

    ee.Initialize()
    gfc = ee.Image("UMD/hansen/global_forest_change_2025_v1_13")
    canopy_mask = gfc.select("treecover2000").gte(CANOPY_THRESHOLD_PCT)
    loss_year = gfc.select("lossyear").updateMask(canopy_mask)
    area_ha_img = ee.Image.pixelArea().divide(10000.0)

    # Register visualization tile template for 2010-2025 loss events
    vis_img = loss_year.updateMask(loss_year.gte(10).And(loss_year.lte(25)))
    map_id = vis_img.getMapId({"min": 10, "max": 25, "palette": ["#f59e0b", "#ea580c", "#dc2626", "#991b1b"]})
    tile_url = map_id["tile_fetcher"].url_format
    now = datetime.now(timezone.utc)

    for yr in YEARS:
        r_stmt = insert(RasterProduct).values(
            source_id=ds.id,
            indicator="tree_cover_loss",
            year=yr,
            region_scope="15",
            processing_version=PROCESSING_VERSION,
            tile_strategy="xyz",
            tile_url_template=tile_url,
            status="ready",
            produced_at=now,
        )
        r_stmt = r_stmt.on_conflict_do_update(
            constraint="uq_raster_product_unique",
            set_={
                "tile_url_template": r_stmt.excluded.tile_url_template,
                "status": "ready",
                "produced_at": now,
            },
        )
        session.execute(r_stmt)

    regions = session.query(GeoRegion).order_by(GeoRegion.inegi_code).all()
    upserted = 0

    for reg in regions:
        if not reg.geom_geojson:
            continue
        ee_geom = ee.Geometry(reg.geom_geojson)
        grouped = (
            area_ha_img.addBands(loss_year)
            .reduceRegion(
                reducer=ee.Reducer.sum().group(groupField=1, groupName="lossyear"),
                geometry=ee_geom,
                scale=30,
                maxPixels=1e10,
            )
            .get("groups")
            .getInfo()
        )
        loss_by_code = {int(g["lossyear"]): float(g["sum"]) for g in (grouped or [])}
        rows = [
            {
                "region_id": reg.inegi_code,
                "source_id": ds.id,
                "year": yr,
                "canopy_threshold_pct": CANOPY_THRESHOLD_PCT,
                "gross_loss_ha": round(loss_by_code.get(yr - 2000, 0.0), 4),
                "treecover_2000_ha": None,
                "collection_version": "v1.13",
                "processing_version": PROCESSING_VERSION,
                "created_at": now,
            }
            for yr in YEARS
        ]
        stmt = insert(RegionLossStat).values(rows)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_region_loss_year_threshold_version",
            set_={
                "gross_loss_ha": stmt.excluded.gross_loss_ha,
                "created_at": stmt.excluded.created_at,
            },
        )
        session.execute(stmt)
        session.commit()
        upserted += len(rows)

    ds.ingest_status = "ready"
    session.commit()
    return upserted


def main(from_json: Optional[str] = None) -> int:
    session = SyncSessionLocal()
    run_log = ProcessingRun(
        job_name="ingest_hansen_tree_loss",
        region_id="15",
        parameters={"canopy_threshold_pct": CANOPY_THRESHOLD_PCT, "years": "2010-2025", "from_json": from_json},
        status="RUNNING",
        started_at=datetime.now(timezone.utc),
        output_version=PROCESSING_VERSION,
    )
    session.add(run_log)
    session.commit()

    try:
        ds = ensure_hansen_datasource(session)
        session.commit()

        if from_json:
            count = ingest_from_json_file(session, ds, pathlib.Path(from_json))
        else:
            count = ingest_from_earth_engine(session, ds)

        run_log.status = "COMPLETED"
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.counts = {"records_upserted": count}
        session.commit()
        print(f"Hansen v1.13 ingestion completed: {count} records upserted.")
        return 0
    except Exception as exc:
        session.rollback()
        # Ensure datasource still exists even if GEE auth is blocked
        ds = ensure_hansen_datasource(session)
        run_log.source_id = ds.id
        run_log.status = "BLOCKED"
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.error_detail = f"External GEE authentication/network unavailable: {exc}"
        session.commit()
        print(f"[BLOCKED] Hansen ingestion requires authenticated Earth Engine or --from-json file: {exc}")
        return 2
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest Hansen GFC v1.13 tree cover loss for Estado de Mexico")
    parser.add_argument("--from-json", type=str, default=None, help="Path to pre-exported JSON records")
    args = parser.parse_args()
    raise SystemExit(main(from_json=args.from_json))
