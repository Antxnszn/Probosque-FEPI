"""
Probosque Multitemporal Forest Viewer — 126 x 16 Completeness Audit CLI (US-23 / RN-01 / RN-02 / RN-10)
Verifies database completeness across Estado de México ('15') + 125 municipalities ('15001'..'15125')
and all 16 official MVP annual cuts (2010..2025) = 2,016 expected region-year slices.
"""

import json
import pathlib
import sys
from typing import Any, Dict, List, Set, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.database import SyncSessionLocal
from app.models.forest import GeoRegion, RasterProduct, RegionYearStat

EXPECTED_REGIONS: Set[str] = {"15"} | {f"15{i:03d}" for i in range(1, 126)}
EXPECTED_YEARS: List[int] = list(range(2010, 2026))
EXPECTED_SLICES_COUNT: int = len(EXPECTED_REGIONS) * len(EXPECTED_YEARS)  # 2,016


def run_completeness_audit(session: Session) -> Dict[str, Any]:
    registered_regions = {r[0] for r in session.query(GeoRegion.inegi_code).all()}
    missing_geo_regions = sorted(EXPECTED_REGIONS - registered_regions)

    present_slices: Set[Tuple[str, int]] = set(
        session.query(RegionYearStat.region_id, RegionYearStat.year)
        .filter(
            RegionYearStat.region_id.in_(EXPECTED_REGIONS),
            RegionYearStat.year >= 2010,
            RegionYearStat.year <= 2025,
        )
        .distinct()
        .all()
    )

    missing_slices: List[Dict[str, Any]] = []
    for reg in sorted(EXPECTED_REGIONS):
        missing_yrs = [y for y in EXPECTED_YEARS if (reg, y) not in present_slices]
        if missing_yrs:
            missing_slices.append({"region_id": reg, "missing_years": missing_yrs})

    duplicate_groups = (
        session.query(
            RegionYearStat.region_id,
            RegionYearStat.source_id,
            RegionYearStat.year,
            RegionYearStat.class_code,
            RegionYearStat.processing_version,
            func.count(RegionYearStat.id),
        )
        .group_by(
            RegionYearStat.region_id,
            RegionYearStat.source_id,
            RegionYearStat.year,
            RegionYearStat.class_code,
            RegionYearStat.processing_version,
        )
        .having(func.count(RegionYearStat.id) > 1)
        .count()
    )

    raster_years = sorted(
        {
            r[0]
            for r in session.query(RasterProduct.year)
            .filter(
                RasterProduct.indicator == "land_cover",
                RasterProduct.year >= 2010,
                RasterProduct.year <= 2025,
                RasterProduct.status == "ready",
            )
            .all()
        }
    )

    ingested_count = len(present_slices)
    completeness_pct = round((ingested_count / EXPECTED_SLICES_COUNT) * 100.0, 2)
    is_complete = (
        len(missing_geo_regions) == 0
        and ingested_count == EXPECTED_SLICES_COUNT
        and duplicate_groups == 0
    )

    return {
        "status": "COMPLETE" if is_complete else "PARTIAL",
        "expected_regions": len(EXPECTED_REGIONS),
        "registered_regions": len(registered_regions & EXPECTED_REGIONS),
        "missing_geo_regions": missing_geo_regions,
        "expected_region_year_slices": EXPECTED_SLICES_COUNT,
        "ingested_region_year_slices": ingested_count,
        "completeness_pct": completeness_pct,
        "regions_with_missing_years_count": len(missing_slices),
        "missing_region_years_sample": missing_slices[:10],
        "duplicate_key_violations": duplicate_groups,
        "ready_land_cover_raster_years": raster_years,
    }


def main() -> int:
    session = SyncSessionLocal()
    try:
        report = run_completeness_audit(session)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["duplicate_key_violations"] == 0 else 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
