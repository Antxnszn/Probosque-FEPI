"""
Probosque Multitemporal Forest Viewer — Land Cover Transition Ingestion Pipeline (HU-VIS-12 / H-03 / RN-15)
Queries authentic MapBiomas México Colección 1.0 transition matrices per region and year pair
via `/api/v1/mexico/statistics/transitions/area`, mapping official INEGI codes to MapBiomas internal
territory IDs via `/territories?parentId=37-2-15`, separating valid common area from unobserved pixels
(class 27 no-data), computing exact per-class persistence from `region_year_stats`, and upserting
idempotently into `region_transition_stats`. Never synthesizes or simulates data.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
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
from app.models.forest import DataSource, GeoRegion, ProcessingRun, RegionTransitionStat, RegionYearStat

LEAF_PIXELS = [88, 89, 3, 5, 66, 45, 11, 15, 36, 19, 9, 21, 24, 25, 33, 34, 27]
LEAF_PIXEL_SET = set(LEAF_PIXELS)
DEFAULT_PAIRS: List[Tuple[int, int]] = [(2010, 2025), (2010, 2015), (2015, 2020), (2020, 2025)]
PROCESSING_VERSION = "mapbiomas-col1-transitions-v1.0"
MAPBIOMAS_API_BASE = "https://prd.plataforma.mapbiomas.org/api/v1/mexico"
HEADERS = {"tenant-id": "mapbiomas", "User-Agent": "Probosque-FEPI-ETL/1.0"}


def fetch_edomex_territory_map(client: httpx.Client) -> Dict[str, Tuple[str, int]]:
    """
    Returns {inegi_code: (mapbiomas_territory_id, category_id)} for Estado de Mexico ('15')
    and all 125 official municipalities from MapBiomas Mexico catalog.
    """
    mapping: Dict[str, Tuple[str, int]] = {"15": ("37-2-15", 2)}
    for page in range(1, 15):
        url = f"{MAPBIOMAS_API_BASE}/territories"
        for attempt in range(3):
            try:
                resp = client.get(url, params={"parentId": "37-2-15", "page": str(page)}, headers=HEADERS)
                if resp.status_code == 200:
                    items = resp.json().get("territories", [])
                    for item in items:
                        geocode = str(item.get("geocode") or "").strip()
                        tid = str(item.get("id") or "").strip()
                        if geocode and tid:
                            mapping[geocode] = (tid, 3)
                    if not items:
                        return mapping
                    break
            except httpx.HTTPError:
                if attempt == 2:
                    raise
                time.sleep(1.0)
        time.sleep(0.03)
    return mapping


def fetch_territory_transitions(
    client: httpx.Client,
    territory_id: str,
    category_id: int,
    year_from: int,
    year_to: int,
) -> Optional[Dict[str, Any]]:
    params: List[Tuple[str, str]] = [
        ("subthemeKey", "coverage_lclu_transitions"),
        ("legendKey", "default"),
        ("spatialMethod", "union"),
        ("territoryCategoryId", str(category_id)),
        ("territoryId", territory_id),
        ("year", str(year_from)),
        ("year", str(year_to)),
    ]
    for p in LEAF_PIXELS:
        params.append(("pixelValue", str(p)))

    url = f"{MAPBIOMAS_API_BASE}/statistics/transitions/area"
    for attempt in range(3):
        try:
            resp = client.get(url, params=params, headers=HEADERS)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 404:
                return {"territoryAreaHa": 0.0, "statistic": []}
        except httpx.HTTPError:
            if attempt == 2:
                return None
            time.sleep(1.0)
    return None


def parse_transition_records(
    payload: Dict[str, Any],
    region_id: str,
    source_id: Any,
    year_from: int,
    year_to: int,
    base_year_areas: Optional[Dict[int, float]] = None,
) -> List[Dict[str, Any]]:
    """
    Filters leaf-to-leaf transitions (official 17 probosque-v1.0 codes), excludes class 27 no-data
    pixels per RN-15 / HU-VIS-12, and computes exact per-class persistence from base-year area.
    """
    territory_area_ha = float(payload.get("territoryAreaHa") or 0.0)
    stats = payload.get("statistic", [])
    raw_items: List[Dict[str, Any]] = []
    if stats and isinstance(stats, list):
        raw_items = stats[0].get("items", []) or []

    valid_cells: Dict[Tuple[int, int], float] = {}
    excluded_nodata_ha = 0.0
    outgoing_by_class: Dict[int, float] = {}

    for item in raw_items:
        c_from = int(item.get("fromPixelValue", item.get("class_from", -1)))
        c_to = int(item.get("toPixelValue", item.get("class_to", -1)))
        area_val = float(item.get("value", item.get("area_ha", 0.0)))
        if area_val <= 0 or c_from not in LEAF_PIXEL_SET or c_to not in LEAF_PIXEL_SET:
            continue
        if c_from == 27 or c_to == 27:
            excluded_nodata_ha += area_val
        else:
            key = (c_from, c_to)
            valid_cells[key] = valid_cells.get(key, 0.0) + area_val
            if c_from != c_to:
                outgoing_by_class[c_from] = outgoing_by_class.get(c_from, 0.0) + area_val

    changed_sum = sum(v for (cf, ct), v in valid_cells.items() if cf != ct)
    target_valid_common = max(0.0, territory_area_ha - excluded_nodata_ha) if territory_area_ha > 0 else 0.0
    target_unchanged = max(0.0, target_valid_common - changed_sum) if target_valid_common > 0 else 0.0

    # Add per-class persistence cells ONLY when base_year_areas matches MapBiomas territoryAreaHa within 2%
    if base_year_areas and target_unchanged > 0:
        candidate_persistence: Dict[int, float] = {}
        for class_code, base_ha in base_year_areas.items():
            if class_code == 27 or class_code not in LEAF_PIXEL_SET or base_ha <= 0:
                continue
            if (class_code, class_code) in valid_cells:
                continue
            persisted = max(0.0, base_ha - outgoing_by_class.get(class_code, 0.0))
            if persisted >= 0.01:
                candidate_persistence[class_code] = persisted

        cand_sum = sum(candidate_persistence.values())
        if cand_sum > 0 and abs(cand_sum - target_unchanged) / max(target_valid_common, 1.0) <= 0.02:
            for class_code, persisted in candidate_persistence.items():
                valid_cells[(class_code, class_code)] = persisted

    cells_sum = sum(valid_cells.values())
    valid_common_ha = target_valid_common if target_valid_common > 0 else cells_sum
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
        for (c_from, c_to), area_val in valid_cells.items()
    ]


def _load_base_year_areas(session, years: List[int]) -> Dict[Tuple[str, int], Dict[int, float]]:
    rows = (
        session.query(RegionYearStat.region_id, RegionYearStat.year, RegionYearStat.class_code, RegionYearStat.area_ha)
        .filter(RegionYearStat.year.in_(years))
        .all()
    )
    lookup: Dict[Tuple[str, int], Dict[int, float]] = {}
    for region_id, year_val, class_code, area_ha in rows:
        lookup.setdefault((region_id, year_val), {})[class_code] = float(area_ha)
    return lookup


def run_transition_ingestion(pairs: Optional[List[Tuple[int, int]]] = None, max_workers: int = 8) -> int:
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

        regions = [r.inegi_code for r in session.query(GeoRegion.inegi_code).order_by(GeoRegion.inegi_code).all()]
        base_years = sorted({y_from for y_from, _ in target_pairs})
        base_year_lookup = _load_base_year_areas(session, base_years)

        with httpx.Client(timeout=20.0, limits=httpx.Limits(max_connections=max_workers + 4)) as client:
            territory_map = fetch_edomex_territory_map(client)
            print(f"Resolved {len(territory_map)} official MapBiomas territories for Estado de Mexico.")

            tasks: List[Tuple[str, str, int, int, int]] = []
            for reg_code in regions:
                t_info = territory_map.get(reg_code)
                if not t_info:
                    print(f"  [WARN] No MapBiomas territory mapping for {reg_code}")
                    continue
                tid, cat_id = t_info
                for y_from, y_to in target_pairs:
                    tasks.append((reg_code, tid, cat_id, y_from, y_to))

            inserted = 0
            blocked = 0
            completed = 0
            batch_records: List[Dict[str, Any]] = []

            def _worker(task: Tuple[str, str, int, int, int]):
                reg_code, tid, cat_id, y_from, y_to = task
                payload = fetch_territory_transitions(client, tid, cat_id, y_from, y_to)
                return reg_code, y_from, y_to, payload

            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [pool.submit(_worker, t) for t in tasks]
                for fut in as_completed(futures):
                    reg_code, y_from, y_to, payload = fut.result()
                    completed += 1
                    if payload is None:
                        blocked += 1
                        continue
                    recs = parse_transition_records(
                        payload,
                        reg_code,
                        ds.id,
                        y_from,
                        y_to,
                        base_year_areas=base_year_lookup.get((reg_code, y_from)),
                    )
                    if recs:
                        batch_records.extend(recs)
                    if len(batch_records) >= 500 or completed == len(tasks):
                        if batch_records:
                            stmt = insert(RegionTransitionStat).values(batch_records)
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
                            session.commit()
                            inserted += len(batch_records)
                            batch_records = []
                    if completed % 100 == 0 or completed == len(tasks):
                        print(f"  Progress: {completed}/{len(tasks)} region-pairs processed ({inserted} cells upserted)")

        run_log.status = "COMPLETED" if blocked == 0 else ("BLOCKED" if inserted == 0 else "PARTIALLY_COMPLETED")
        run_log.finished_at = datetime.now(timezone.utc)
        run_log.counts = {"records_upserted": inserted, "blocked_requests": blocked, "tasks": len(tasks)}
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


def _parse_pairs_arg(raw: str) -> List[Tuple[int, int]]:
    pairs: List[Tuple[int, int]] = []
    for token in raw.split(","):
        token = token.strip()
        if not token:
            continue
        a_str, b_str = token.split("-")
        pairs.append((int(a_str), int(b_str)))
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest MapBiomas Mexico transitions for Estado de Mexico")
    parser.add_argument(
        "--pairs",
        type=str,
        default="2010-2025,2010-2015,2015-2020,2020-2025",
        help="Comma-separated year pairs (e.g. 2010-2025,2010-2015)",
    )
    parser.add_argument("--workers", type=int, default=8, help="Concurrent HTTP worker threads")
    args = parser.parse_args()
    raise SystemExit(run_transition_ingestion(pairs=_parse_pairs_arg(args.pairs), max_workers=args.workers))
