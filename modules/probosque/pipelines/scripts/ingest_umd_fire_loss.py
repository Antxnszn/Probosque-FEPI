"""
Probosque Multitemporal Forest Viewer — UMD/GLAD v1.13 Tree Cover Loss Due to Fires Pipeline
Downloads official open-access UMD/GLAD Tree Cover Loss Due to Fires v1.13 (Tyukavina et al., 2022,
updated through 2025, canopy cover >= 30%) high-resolution z=12 (512x512, ~18m) raster tiles for
Estado de Mexico, aligns pixel-for-pixel against the official 30m (0.00025 deg) Hansen GFC v1.13
lossyear mosaic (`data/hansen/edomex_hansen_v1_13_t30.npz`), persists `edomex_fire_loss_v1_13_t30.npz`
for permanent self-hosted XYZ PNG tiles, and upserts exact geodesic hectares (`2010..2025`) for Estado
de Mexico ('15') and all 125 municipalities into `region_fire_loss_stats` and `raster_products`.
Never fabricates synthetic wildfire statistics.
"""

import argparse
import asyncio
from datetime import datetime, timezone
from io import BytesIO
import json
import math
import pathlib
import sys
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np
from PIL import Image
from sqlalchemy.dialects.postgresql import insert
import yaml

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BASE_DIR.parent.parent if BASE_DIR.parent.name == "modules" else BASE_DIR
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.database import SyncSessionLocal
from app.models.forest import (
    DataSource,
    GeoRegion,
    ProcessingRun,
    RasterProduct,
    RegionFireLossStat,
    RegionLossStat,
)

YEARS = list(range(2010, 2026))
CANOPY_THRESHOLD_PCT = 30
PROCESSING_VERSION = "umd-fire-loss-v1.13-t30"
GFW_FIRE_TILE_URL = (
    "https://tiles.globalforestwatch.org/umd_tree_cover_loss_from_fires/v1.13/tcd_30/{z}/{x}/{y}.png"
)
HANSEN_DEG_PER_PX = 0.00025
TILE_ZOOM = 12
TILE_PX = 512


def _deg2num(lat: float, lon: float, zoom: int) -> Tuple[int, int]:
    lat_r = math.radians(lat)
    n = float(1 << zoom)
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(lat_r)) / math.pi) / 2.0 * n)
    return x, y


def ensure_fire_datasource(session) -> DataSource:
    ds = session.query(DataSource).filter_by(key="umd_fire_loss").first()
    cfg_candidates = [
        BASE_DIR / "pipelines" / "configs" / "data_sources.yaml",
        pathlib.Path("/pipelines/configs/data_sources.yaml"),
        pathlib.Path("/app/app/configs/data_sources.yaml"),
    ]
    cfg_path = next((p for p in cfg_candidates if p.exists()), cfg_candidates[0])
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["sources"]["umd_fire_loss"]
    if ds:
        ds.provider = cfg["provider"]
        ds.product = cfg["product"]
        ds.collection_version = cfg["collection_version"]
        ds.asset_id = cfg["asset_id"]
        ds.citation = cfg["citation"]
        ds.methodology_url = cfg.get("methodology_url")
        session.flush()
        return ds

    ds = DataSource(
        key="umd_fire_loss",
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


def _load_inegi_geometries() -> Dict[str, Dict[str, Any]]:
    inegi_candidates = [
        REPO_ROOT / "data" / "inegi",
        REPO_ROOT / "data" / "probosque" / "inegi",
        pathlib.Path("/data/inegi"),
    ]
    inegi_dir = next((p for p in inegi_candidates if p.exists()), inegi_candidates[0])

    geoms: Dict[str, Dict[str, Any]] = {}
    state_path = inegi_dir / "edomex_state.geojson"
    if state_path.exists():
        state_fc = json.loads(state_path.read_text(encoding="utf-8"))
        if state_fc.get("features"):
            geoms["15"] = state_fc["features"][0]["geometry"]

    mun_path = inegi_dir / "edomex_125_municipios.geojson"
    if mun_path.exists():
        mun_fc = json.loads(mun_path.read_text(encoding="utf-8"))
        for feat in mun_fc.get("features", []):
            code = feat.get("properties", {}).get("inegi_code")
            if code and feat.get("geometry"):
                geoms[str(code)] = feat["geometry"]
    return geoms


def _pixel_area_ha_per_row(height: int, min_lat: float, max_lat: float) -> np.ndarray:
    earth_r = 6371008.8
    d_rad = math.radians(HANSEN_DEG_PER_PX)
    lats = max_lat - (np.arange(height, dtype=np.float64) + 0.5) * HANSEN_DEG_PER_PX
    area_m2 = (earth_r * d_rad) * (earth_r * d_rad * np.cos(np.radians(lats)))
    return area_m2 / 10000.0


async def _download_fire_tile_mosaic_async(
    bounds: Tuple[float, float, float, float]
) -> Tuple[np.ndarray, int, int]:
    min_lon, min_lat, max_lon, max_lat = bounds
    x0, y0 = _deg2num(max_lat, min_lon, TILE_ZOOM)
    x1, y1 = _deg2num(min_lat, max_lon, TILE_ZOOM)
    nx = x1 - x0 + 1
    ny = y1 - y0 + 1
    total_tiles = nx * ny
    print(f"Downloading {total_tiles} UMD Fire Loss v1.13 tiles (z={TILE_ZOOM}, x={x0}..{x1}, y={y0}..{y1})...")

    wm_mosaic = np.zeros((ny * TILE_PX, nx * TILE_PX), dtype=np.uint8)
    sem = asyncio.Semaphore(24)
    completed = {"n": 0, "failed": 0}

    async with httpx.AsyncClient(
        timeout=25.0,
        follow_redirects=True,
        headers={"User-Agent": "Probosque-FEPI-Visor/1.0"},
    ) as client:

        async def fetch_one(tx: int, ty: int) -> None:
            url = GFW_FIRE_TILE_URL.format(z=TILE_ZOOM, x=tx, y=ty)
            content: Optional[bytes] = None
            async with sem:
                for attempt in range(3):
                    try:
                        resp = await client.get(url)
                        if resp.status_code == 200 and resp.content:
                            content = resp.content
                            break
                        if resp.status_code == 404:
                            break
                    except httpx.HTTPError:
                        await asyncio.sleep(0.4 * (attempt + 1))

            if content:
                img = Image.open(BytesIO(content)).convert("RGBA")
                if img.size != (TILE_PX, TILE_PX):
                    img = img.resize((TILE_PX, TILE_PX), resample=Image.Resampling.NEAREST)
                arr = np.array(img, dtype=np.uint8)
                # Channel B stores lossyear (1..25 -> 2001..2025) where alpha > 0 and R > 0
                valid = (arr[:, :, 3] > 0) & (arr[:, :, 0] > 0) & (arr[:, :, 2] >= 10) & (arr[:, :, 2] <= 25)
                tile_codes = np.where(valid, arr[:, :, 2], 0).astype(np.uint8)
                r_off = (ty - y0) * TILE_PX
                c_off = (tx - x0) * TILE_PX
                wm_mosaic[r_off : r_off + TILE_PX, c_off : c_off + TILE_PX] = tile_codes
            else:
                completed["failed"] += 1

            completed["n"] += 1
            if completed["n"] % 125 == 0 or completed["n"] == total_tiles:
                print(f"  Fetched {completed['n']}/{total_tiles} tiles...")

        tasks = [fetch_one(tx, ty) for tx in range(x0, x1 + 1) for ty in range(y0, y1 + 1)]
        await asyncio.gather(*tasks)

    if completed["failed"] > total_tiles * 0.05:
        raise RuntimeError(f"Too many fire tile requests failed ({completed['failed']}/{total_tiles}).")

    return wm_mosaic, x0, y0


def _align_fire_to_hansen_grid(
    hansen_loss: np.ndarray,
    bounds: Tuple[float, float, float, float],
    wm_mosaic: np.ndarray,
    x0: int,
    y0: int,
) -> np.ndarray:
    """
    Projects each active 30m Hansen GFC v1.13 loss pixel (lossyear 10..25) into the z=12 (512px)
    WebMercator UMD Fire Loss mosaic and marks it as fire-driven if the matching lossyear code
    appears at the pixel center or immediate 1-subpixel (±18m) reprojection neighborhood.
    """
    min_lon, min_lat, max_lon, max_lat = bounds
    height, width = hansen_loss.shape
    global_px = float((1 << TILE_ZOOM) * TILE_PX)

    cols = np.arange(width, dtype=np.float64) + 0.5
    lons = min_lon + cols * HANSEN_DEG_PER_PX
    wm_x = np.round(((lons + 180.0) / 360.0) * global_px - x0 * TILE_PX).astype(np.int32)

    rows = np.arange(height, dtype=np.float64) + 0.5
    lats_rad = np.radians(max_lat - rows * HANSEN_DEG_PER_PX)
    wm_y = np.round((1.0 - np.arcsinh(np.tan(lats_rad)) / math.pi) * 0.5 * global_px - y0 * TILE_PX).astype(
        np.int32
    )

    nz_r, nz_c = np.nonzero((hansen_loss >= 10) & (hansen_loss <= 25))
    codes = hansen_loss[nz_r, nz_c]
    py = wm_y[nz_r]
    px = wm_x[nz_c]

    mh, mw = wm_mosaic.shape
    matched = np.zeros(len(codes), dtype=bool)
    for dy in (0, -1, 1):
        for dx in (0, -1, 1):
            yy = np.clip(py + dy, 0, mh - 1)
            xx = np.clip(px + dx, 0, mw - 1)
            matched |= wm_mosaic[yy, xx] == codes

    fire_grid = np.zeros_like(hansen_loss, dtype=np.uint8)
    fire_grid[nz_r[matched], nz_c[matched]] = codes[matched]
    return fire_grid


def _register_local_fire_rasters(session, ds: DataSource, now: datetime) -> None:
    for yr in YEARS:
        tile_url = f"/api/v1/forest/tiles/fire-loss/{yr}/{{z}}/{{x}}/{{y}}.png"
        r_stmt = insert(RasterProduct).values(
            source_id=ds.id,
            indicator="fire_loss",
            year=yr,
            region_scope="15",
            processing_version=PROCESSING_VERSION,
            tile_strategy="local_xyz",
            tile_url_template=tile_url,
            status="ready",
            valid_pixel_fraction=1.0,
            produced_at=now,
            extra_metadata={
                "canopy_threshold_pct": CANOPY_THRESHOLD_PCT,
                "source": "UMD-GLAD-TCLF-v1.13",
            },
        )
        r_stmt = r_stmt.on_conflict_do_update(
            constraint="uq_raster_product_unique",
            set_={
                "tile_strategy": r_stmt.excluded.tile_strategy,
                "tile_url_template": r_stmt.excluded.tile_url_template,
                "status": "ready",
                "produced_at": now,
                "extra_metadata": r_stmt.excluded.extra_metadata,
            },
        )
        session.execute(r_stmt)


def ingest_umd_fire_loss(session, ds: DataSource, refresh_tiles: bool = False) -> int:
    from rasterio.features import geometry_mask
    from rasterio.transform import from_bounds

    hansen_npz_path = REPO_ROOT / "data" / "hansen" / "edomex_hansen_v1_13_t30.npz"
    if not hansen_npz_path.exists() and pathlib.Path("/data/hansen/edomex_hansen_v1_13_t30.npz").exists():
        hansen_npz_path = pathlib.Path("/data/hansen/edomex_hansen_v1_13_t30.npz")
    if not hansen_npz_path.exists():
        raise RuntimeError(
            f"Required baseline Hansen v1.13 raster not found at {hansen_npz_path}. Run ingest_hansen_tree_loss.py first."
        )

    archive = np.load(hansen_npz_path)
    hansen_loss = archive["lossyear"].astype(np.uint8)
    b_arr = archive["bounds"].astype(np.float64)
    bounds = (float(b_arr[0]), float(b_arr[1]), float(b_arr[2]), float(b_arr[3]))
    min_lon, min_lat, max_lon, max_lat = bounds
    height, width = hansen_loss.shape

    out_dir = hansen_npz_path.parent
    fire_npz_path = out_dir / "edomex_fire_loss_v1_13_t30.npz"

    if fire_npz_path.exists() and not refresh_tiles:
        print(f"Loading existing aligned UMD Fire Loss v1.13 raster from {fire_npz_path}...")
        fire_loss_grid = np.load(fire_npz_path)["lossyear"].astype(np.uint8)
    else:
        wm_mosaic, x0, y0 = asyncio.run(_download_fire_tile_mosaic_async(bounds))
        print("Aligning UMD Fire Loss v1.13 mosaic with official 30m Hansen GFC v1.13 grid...")
        fire_loss_grid = _align_fire_to_hansen_grid(hansen_loss, bounds, wm_mosaic, x0, y0)
        del wm_mosaic

        out_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            fire_npz_path,
            lossyear=fire_loss_grid,
            bounds=np.array(bounds, dtype=np.float64),
        )
        print(
            f"Saved permanent Estado de Mexico UMD Fire Loss v1.13 raster: {fire_npz_path} "
            f"({fire_npz_path.stat().st_size / 1024:.1f} KB)"
        )

    geoms = _load_inegi_geometries()
    row_area_ha = _pixel_area_ha_per_row(height, min_lat, max_lat)

    # Preload official Hansen gross_loss_ha from DB so non_fire_loss_ha + fire_loss_ha == total_gross_loss_ha
    existing_gross: Dict[Tuple[str, int], float] = {}
    for row in session.query(RegionLossStat.region_id, RegionLossStat.year, RegionLossStat.gross_loss_ha).filter(
        RegionLossStat.canopy_threshold_pct == CANOPY_THRESHOLD_PCT
    ):
        existing_gross[(row.region_id, row.year)] = float(row.gross_loss_ha)

    regions = session.query(GeoRegion).order_by(GeoRegion.inegi_code).all()
    now = datetime.now(timezone.utc)
    all_rows: List[Dict[str, Any]] = []

    for idx, reg in enumerate(regions, 1):
        geom = geoms.get(reg.inegi_code) or reg.geom_geojson
        if not geom:
            continue

        r_min_lon, r_min_lat, r_max_lon, r_max_lat = reg.bbox
        c0 = max(0, int(math.floor((r_min_lon - min_lon) / HANSEN_DEG_PER_PX)) - 2)
        c1 = min(width, int(math.ceil((r_max_lon - min_lon) / HANSEN_DEG_PER_PX)) + 2)
        r0 = max(0, int(math.floor((max_lat - r_max_lat) / HANSEN_DEG_PER_PX)) - 2)
        r1 = min(height, int(math.ceil((max_lat - r_min_lat) / HANSEN_DEG_PER_PX)) + 2)
        sub_h = r1 - r0
        sub_w = c1 - c0
        if sub_h <= 0 or sub_w <= 0:
            continue

        sub_min_lon = min_lon + c0 * HANSEN_DEG_PER_PX
        sub_max_lon = min_lon + c1 * HANSEN_DEG_PER_PX
        sub_max_lat = max_lat - r0 * HANSEN_DEG_PER_PX
        sub_min_lat = max_lat - r1 * HANSEN_DEG_PER_PX
        sub_transform = from_bounds(sub_min_lon, sub_min_lat, sub_max_lon, sub_max_lat, sub_w, sub_h)

        inside = geometry_mask([geom], out_shape=(sub_h, sub_w), transform=sub_transform, invert=True)
        sub_fire = fire_loss_grid[r0:r1, c0:c1]
        sub_hansen = hansen_loss[r0:r1, c0:c1]
        sub_areas = row_area_ha[r0:r1, None]

        for yr in YEARS:
            code = yr - 2000
            f_mask = inside & (sub_fire == code)
            fire_ha = float(np.sum(np.where(f_mask, sub_areas, 0.0))) if np.any(f_mask) else 0.0

            db_gross = existing_gross.get((reg.inegi_code, yr))
            if db_gross is not None:
                gross_ha = db_gross
            else:
                h_mask = inside & (sub_hansen == code)
                gross_ha = float(np.sum(np.where(h_mask, sub_areas, 0.0))) if np.any(h_mask) else 0.0

            fire_ha_clamped = min(fire_ha, gross_ha)
            non_fire_ha = max(0.0, gross_ha - fire_ha_clamped)

            all_rows.append(
                {
                    "region_id": reg.inegi_code,
                    "source_id": ds.id,
                    "year": yr,
                    "canopy_threshold_pct": CANOPY_THRESHOLD_PCT,
                    "fire_loss_ha": round(fire_ha_clamped, 4),
                    "non_fire_loss_ha": round(non_fire_ha, 4),
                    "total_gross_loss_ha": round(gross_ha, 4),
                    "collection_version": "v1.13",
                    "processing_version": PROCESSING_VERSION,
                    "created_at": now,
                }
            )

        if idx % 25 == 0 or idx == len(regions):
            print(f"  Computed UMD Fire Loss v1.13 stats: {idx}/{len(regions)} regions")

    upserted = 0
    if all_rows:
        chunk = 500
        for i in range(0, len(all_rows), chunk):
            stmt = insert(RegionFireLossStat).values(all_rows[i : i + chunk])
            stmt = stmt.on_conflict_do_update(
                constraint="uq_region_fire_loss_year_threshold_version",
                set_={
                    "fire_loss_ha": stmt.excluded.fire_loss_ha,
                    "non_fire_loss_ha": stmt.excluded.non_fire_loss_ha,
                    "total_gross_loss_ha": stmt.excluded.total_gross_loss_ha,
                    "created_at": stmt.excluded.created_at,
                },
            )
            session.execute(stmt)
        upserted = len(all_rows)

    _register_local_fire_rasters(session, ds, now)
    ds.ingest_status = "ready"
    session.commit()
    return upserted


def ingest_from_json_file(session, ds: DataSource, json_path: pathlib.Path) -> int:
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    rows: List[Dict[str, Any]] = []

    for item in payload.get("records", []):
        yr = int(item["year"])
        if yr < 2010 or yr > 2025:
            continue
        rows.append(
            {
                "region_id": str(item["region_id"]),
                "source_id": ds.id,
                "year": yr,
                "canopy_threshold_pct": int(item.get("canopy_threshold_pct", CANOPY_THRESHOLD_PCT)),
                "fire_loss_ha": round(float(item["fire_loss_ha"]), 4),
                "non_fire_loss_ha": round(float(item["non_fire_loss_ha"]), 4),
                "total_gross_loss_ha": round(float(item["total_gross_loss_ha"]), 4),
                "collection_version": "v1.13",
                "processing_version": PROCESSING_VERSION,
                "created_at": now,
            }
        )

    if rows:
        chunk = 500
        for i in range(0, len(rows), chunk):
            stmt = insert(RegionFireLossStat).values(rows[i : i + chunk])
            stmt = stmt.on_conflict_do_update(
                constraint="uq_region_fire_loss_year_threshold_version",
                set_={
                    "fire_loss_ha": stmt.excluded.fire_loss_ha,
                    "non_fire_loss_ha": stmt.excluded.non_fire_loss_ha,
                    "total_gross_loss_ha": stmt.excluded.total_gross_loss_ha,
                    "created_at": stmt.excluded.created_at,
                },
            )
            session.execute(stmt)

    _register_local_fire_rasters(session, ds, now)
    ds.ingest_status = "ready"
    session.commit()
    return len(rows)


def main(refresh_tiles: bool = False, from_json: Optional[str] = None) -> int:
    session = SyncSessionLocal()
    run_log = ProcessingRun(
        job_name="ingest_umd_fire_loss",
        region_id="15",
        parameters={
            "canopy_threshold_pct": CANOPY_THRESHOLD_PCT,
            "years": "2010-2025",
            "refresh_tiles": refresh_tiles,
            "from_json": from_json,
        },
        status="RUNNING",
        started_at=datetime.now(timezone.utc),
        output_version=PROCESSING_VERSION,
    )
    session.add(run_log)
    session.commit()

    try:
        ds = ensure_fire_datasource(session)
        session.commit()

        if from_json:
            count = ingest_from_json_file(session, ds, pathlib.Path(from_json))
        else:
            count = ingest_umd_fire_loss(session, ds, refresh_tiles=refresh_tiles)
        run_log.source_id = ds.id
        run_log.status = "COMPLETED"
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.counts = {"records_upserted": count}
        session.commit()
        print(f"UMD Fire Loss v1.13 ingestion completed: {count} records upserted.")
        return 0
    except Exception as exc:
        session.rollback()
        ds = ensure_fire_datasource(session)
        run_log.source_id = ds.id
        run_log.status = "BLOCKED"
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.error_detail = str(exc)
        session.commit()
        print(f"[BLOCKED] UMD Fire Loss ingestion failed: {exc}")
        return 2
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest UMD/GLAD v1.13 tree cover loss due to fires for Estado de Mexico")
    parser.add_argument("--refresh-tiles", action="store_true", help="Force re-downloading tiles even if local npz exists")
    parser.add_argument("--from-json", type=str, default=None, help="Path to pre-computed JSON records")
    args = parser.parse_args()
    raise SystemExit(main(refresh_tiles=args.refresh_tiles, from_json=args.from_json))
