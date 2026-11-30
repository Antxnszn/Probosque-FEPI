"""
Probosque Multitemporal Forest Viewer — Land Cover Transition Ingestion Pipeline (HU-VIS-12 / H-03 / RN-15)
Queries authentic MapBiomas México Colección 1.0 transition matrices per region and year pair,
separating valid common area from unobserved pixels (class 27 no-data), and upserts idempotently
into `region_transition_stats`. Never synthesizes or simulates data when external API is unreachable.
"""

from datetime import datetime, timezone
import pathlib
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.dialects.postgresql import insert

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.database import SyncSessionLocal
from app.models.forest import DataSource, GeoRegion, ProcessingRun, RegionTransitionStat

LEAF_PIXELS = [88, 89, 3, 5, 66, 45, 11, 15, 36, 19, 9, 21, 24, 25, 33, 34, 27]
DEFAULT_PAIRS: List[Tuple[int, int]] = [(2010, 2025), (2010, 2015), (2015, 2020), (2020, 2025)]
PROCESSING_VERSION = "mapbiomas-col1-transitions-v1.0"
MAPBIOMAS_API_BASE = "https://prd.plataforma.mapbiomas.org/api/v1/mexico"
HEADERS = {"tenant-id": "mapbiomas", "User-Agent": "Probosque-FEPI-ETL/1.0"}


def fetch_territory_transitions(
    client: httpx.Client,
    territory_id: str,
    category_id: int,
    year_from: int,
    year_to: int,
) -> Optional[List[Dict[str, Any]]]:
    params: List[Tuple[str, str]] = [
        ("subthemeKey", "transitions_lclu"),
        ("legendKey", "default"),
        ("spatialMethod", "union"),
        ("territoryCategoryId", str(category_id)),
        ("territoryId", territory_id),
        ("year", f"{year_from},{year_to}"),
    ]
    for p in LEAF_PIXELS:
        params.append(("pixelValue", str(p)))

    url = f"{MAPBIOMAS_API_BASE}/statistics/transitions"
    for attempt in range(3):
        try:
            resp = client.get(url, params=params, headers=HEADERS)
            if resp.status_code == 200:
                payload = resp.json()
                return payload.get("statistic", payload.get("transitions", []))
            if resp.status_code == 404:
                return []
        except httpx.HTTPError:
            if attempt == 2:
                return None
            time.sleep(1.0)
    return None


def parse_transition_records(
    raw_items: List[Dict[str, Any]],
    region_id: str,
    source_id: Any,
    year_from: int,
    year_to: int,
) -> List[Dict[str, Any]]:
    """
    Separates valid observed transitions (class_from != 27 and class_to != 27) from
    unobserved no-data pixels (class 27 in either year) per RN-15 / HU-VIS-12.
    """
    valid_cells: List[Tuple[int, int, float]] = []
    excluded_nodata_ha = 0.0

    for item in raw_items:
        c_from = int(item.get("fromPixelValue", item.get("class_from", -1)))
        c_to = int(item.get("toPixelValue", item.get("class_to", -1)))
        area_val = float(item.get("value", item.get("area_ha", 0.0)))
        if c_from < 0 or c_to < 0 or area_val <= 0:
            continue
        if c_from == 27 or c_to == 27:
            excluded_nodata_ha += area_val
        else:
            valid_cells.append((c_from, c_to, area_val))

    valid_common_ha = sum(v[2] for v in valid_cells)
    now = datetime.now(timezone.utc)

    return [
        {
            "region_id": region_id,
            "source_id": source_id,
            "year_from": year_from,
            "year_to": year_to,
            "class_from": c_from,
            "class_to": c_to,
            "area_ha": round(area_val, 4),
            "valid_common_area_ha": round(valid_common_ha, 4),
            "excluded_nodata_ha": round(excluded_nodata_ha, 4),
            "collection_version": "1.0",
            "processing_version": PROCESSING_VERSION,
            "created_at": now,
        }
        for (c_from, c_to, area_val) in valid_cells
    ]


def run_transition_ingestion(pairs: Optional[List[Tuple[int, int]]] = None) -> int:
    target_pairs = pairs or DEFAULT_PAIRS
    session = SyncSessionLocal()
    run_log = ProcessingRun(
        job_name="ingest_mapbiomas_transitions",
        region_id="15",
        parameters={"pairs": [f"{a}-{b}" for a, b in target_pairs]},
        status="RUNNING",
        started_at=datetime.now(timezone.utc),
        output_version=PROCESSING_VERSION,
    )
    session.add(run_log)
    session.commit()

    try:
        ds = session.query(DataSource).filter_by(key="mapbiomas_mexico").first()
        if not ds:
            raise RuntimeError("DataSource 'mapbiomas_mexico' not found in database.")

        regions = session.query(GeoRegion).order_by(GeoRegion.inegi_code).all()
        inserted = 0
        blocked = 0

        with httpx.Client(timeout=15.0) as client:
            for reg in regions:
                territory_id = "37-2-15" if reg.inegi_code == "15" else f"37-3-{reg.inegi_code}"
                category_id = 2 if reg.inegi_code == "15" else 3
                for y_from, y_to in target_pairs:
                    raw = fetch_territory_transitions(client, territory_id, category_id, y_from, y_to)
                    if raw is None:
                        blocked += 1
                        continue
                    records = parse_transition_records(raw, reg.inegi_code, ds.id, y_from, y_to)
                    if records:
                        stmt = insert(RegionTransitionStat).values(records)
                        stmt = stmt.on_conflict_do_update(
                            constraint="uq_region_transition_pair_version",
                            set_={
                                "area_ha": stmt.excluded.area_ha,
                                "valid_common_area_ha": stmt.excluded.valid_common_area_ha,
                                "excluded_nodata_ha": stmt.excluded.excluded_nodata_ha,
                                "created_at": stmt.excluded.created_at,
                            },
                        )
                        session.execute(stmt)
                        inserted += len(records)
                session.commit()

        run_log.status = "COMPLETED" if blocked == 0 else ("BLOCKED" if inserted == 0 else "PARTIALLY_COMPLETED")
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.counts = {"records_upserted": inserted, "blocked_requests": blocked}
        session.commit()
        print(f"Transition ingestion finished: status={run_log.status}, upserted={inserted}, blocked={blocked}")
        return 0 if inserted > 0 or blocked == 0 else 2
    except Exception as exc:
        session.rollback()
        run_log.status = "FAILED"
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.error_detail = str(exc)
        session.commit()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(run_transition_ingestion())
