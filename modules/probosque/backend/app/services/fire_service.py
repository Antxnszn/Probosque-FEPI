"""
Wildfire Intelligence & Satellite Thermal Monitoring Service for Probosque Forest Viewer.
Integrates three strictly separated, scientifically traceable real sources:
1. UMD / GLAD Tree Cover Loss Due to Fires v1.13 (Tyukavina et al., 2022, 30 m, 2010-2025) persisted in PostgreSQL.
2. NASA FIRMS Near-Real-Time Active Fire / Thermal Anomalies (VIIRS 375 m NOAA-20/21/S-NPP & MODIS C6.1 1 km)
   with exact spatial point-in-polygon assignment against INEGI's 125 Estado de Mexico municipalities.
3. Open-Meteo Live Surface Meteorological Telemetry (temperature, relative humidity, 10 m wind, VPD, 7d rain)
   for transparent meteorological fire-spread propensity evaluation.
"""

import asyncio
import csv
from datetime import datetime, timezone
import io
import logging
from typing import Any, Dict, List, Optional, Tuple

import httpx
from shapely.geometry import Point, shape
from shapely.prepared import PreparedGeometry, prep
from sqlalchemy.exc import SQLAlchemyError

from app.models.forest import DataSource, RegionFireLossStat
from app.schemas.forest import (
    ActiveFiresResponse,
    DailyHotspotCount,
    FireLossStatsResponse,
    FireLossYearStat,
    FireWeatherResponse,
    MunicipalFireSummaryItem,
    MunicipalFireSummaryResponse,
    MunicipalHotspotCount,
    RegionDetail,
    RegionSummary,
    ThermalHotspot,
)

logger = logging.getLogger(__name__)

FIRMS_CACHE_TTL_SECONDS = 900       # 15 minutes positive cache
FIRMS_NEG_CACHE_TTL_SECONDS = 60    # 60 seconds negative backoff
WEATHER_CACHE_TTL_SECONDS = 1200    # 20 minutes weather cache
EDOMEX_BBOX_FILTER = (-100.65, 18.33, -98.56, 20.32)  # min_lon, min_lat, max_lon, max_lat

FIRMS_FEEDS: Dict[str, List[Tuple[str, str, str]]] = {
    "24h": [
        (
            "NOAA-20",
            "VIIRS 375m (NOAA-20)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Central_America_24h.csv",
        ),
        (
            "NOAA-21",
            "VIIRS 375m (NOAA-21)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Central_America_24h.csv",
        ),
        (
            "Suomi-NPP",
            "VIIRS 375m (S-NPP)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Central_America_24h.csv",
        ),
        (
            "Terra/Aqua",
            "MODIS 1km (C6.1)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Central_America_24h.csv",
        ),
    ],
    "48h": [
        (
            "NOAA-20",
            "VIIRS 375m (NOAA-20)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Central_America_48h.csv",
        ),
        (
            "NOAA-21",
            "VIIRS 375m (NOAA-21)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Central_America_48h.csv",
        ),
        (
            "Suomi-NPP",
            "VIIRS 375m (S-NPP)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Central_America_48h.csv",
        ),
        (
            "Terra/Aqua",
            "MODIS 1km (C6.1)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Central_America_48h.csv",
        ),
    ],
    "7d": [
        (
            "NOAA-20",
            "VIIRS 375m (NOAA-20)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Central_America_7d.csv",
        ),
        (
            "NOAA-21",
            "VIIRS 375m (NOAA-21)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Central_America_7d.csv",
        ),
        (
            "Suomi-NPP",
            "VIIRS 375m (S-NPP)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Central_America_7d.csv",
        ),
        (
            "Terra/Aqua",
            "MODIS 1km (C6.1)",
            "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Central_America_7d.csv",
        ),
    ],
}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _normalize_confidence(raw: str) -> str:
    val = (raw or "").strip().lower()
    if val in ("h", "high"):
        return "high"
    if val in ("l", "low"):
        return "low"
    if val in ("n", "nominal"):
        return "nominal"
    try:
        num = float(val)
        if num >= 80:
            return "high"
        if num < 35:
            return "low"
        return "nominal"
    except ValueError:
        return "nominal"


def _format_acq_time_utc(raw: str) -> str:
    padded = (raw or "").strip().zfill(4)
    if len(padded) >= 4 and padded[:4].isdigit():
        return f"{padded[:2]}:{padded[2:4]} UTC"
    return raw or "00:00 UTC"


def _classify_pressure_category(fire_loss_ha: float) -> str:
    if fire_loss_ha <= 0.01:
        return "none"
    if fire_loss_ha >= 150.0:
        return "very_high"
    if fire_loss_ha >= 50.0:
        return "high"
    if fire_loss_ha >= 10.0:
        return "moderate"
    return "low"


def _evaluate_meteorological_propensity(
    temp_c: float,
    rh_pct: float,
    wind_kmh: float,
    vpd_kpa: Optional[float],
    rain_7d_mm: Optional[float],
) -> Tuple[str, int, str]:
    """
    Transparent, deterministic meteorological fire-spread propensity score (0..100)
    derived strictly from observed surface humidity, wind speed, temperature, VPD, and 7-day rain.
    """
    # Relative humidity factor (0..38 pts): < 20% critical
    rh_pts = max(0.0, min(38.0, (65.0 - rh_pct) * 0.76))
    # Wind factor at 10 m (0..24 pts): > 25 km/h accelerates spread
    wind_pts = max(0.0, min(24.0, wind_kmh * 0.85))
    # Temperature factor (0..18 pts)
    temp_pts = max(0.0, min(18.0, (temp_c - 10.0) * 0.9))
    # 7-day dryness factor (0..12 pts)
    dry_pts = 12.0 if rain_7d_mm is None else max(0.0, 12.0 - min(12.0, rain_7d_mm * 1.2))
    # VPD factor (0..8 pts)
    vpd_pts = 0.0 if vpd_kpa is None else max(0.0, min(8.0, vpd_kpa * 3.5))

    score = int(round(min(100.0, max(0.0, rh_pts + wind_pts + temp_pts + dry_pts + vpd_pts))))
    if score >= 75:
        level = "extreme"
        note = "Humedad relativa muy baja y viento favorable a propagación rápida en superficie."
    elif score >= 52:
        level = "high"
        note = "Condiciones secas con propensión elevada de ignición y propagación superficial."
    elif score >= 30:
        level = "moderate"
        note = "Condiciones meteorológicas moderadas; mantener vigilancia en zonas de interfaz."
    else:
        level = "low"
        note = "Humedad ambiental favorable y baja propensión meteorológica de propagación."
    return level, score, note


class FireMonitorHelper:
    def __init__(self) -> None:
        self._spatial_index: Optional[List[Tuple[str, str, Tuple[float, float, float, float], PreparedGeometry]]] = None
        self._firms_cache: Dict[str, Dict[str, Any]] = {}
        self._firms_fail_cache: Dict[str, datetime] = {}
        self._firms_locks: Dict[str, asyncio.Lock] = {}
        self._weather_cache: Dict[str, Dict[str, Any]] = {}

    def _get_lock(self, key: str) -> asyncio.Lock:
        lock = self._firms_locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._firms_locks[key] = lock
        return lock

    def _ensure_spatial_index(
        self, municipalities_geojson: Dict[str, Any]
    ) -> List[Tuple[str, str, Tuple[float, float, float, float], PreparedGeometry]]:
        if self._spatial_index is not None:
            return self._spatial_index

        index: List[Tuple[str, str, Tuple[float, float, float, float], PreparedGeometry]] = []
        for feat in municipalities_geojson.get("features", []):
            props = feat.get("properties") or {}
            code = props.get("inegi_code")
            name = props.get("name") or code
            geom_raw = feat.get("geometry")
            if not code or not geom_raw:
                continue
            geom = shape(geom_raw)
            index.append((str(code), str(name), geom.bounds, prep(geom)))
        self._spatial_index = index
        return index

    def get_fire_loss_stats(
        self,
        get_session_fn,
        region_detail: RegionDetail,
        year_from: int,
        year_to: int,
        unavailable_exc_cls,
    ) -> FireLossStatsResponse:
        canonical_id = region_detail.inegi_code
        name = region_detail.name

        rows_by_year: Dict[int, Tuple[float, float, float]] = {}
        session = get_session_fn()
        try:
            ds = session.query(DataSource.id).filter_by(key="umd_fire_loss").first()
            filters = [
                RegionFireLossStat.region_id == canonical_id,
                RegionFireLossStat.year >= year_from,
                RegionFireLossStat.year <= year_to,
                RegionFireLossStat.canopy_threshold_pct == 30,
            ]
            if ds:
                filters.append(RegionFireLossStat.source_id == ds[0])
            latest_row = (
                session.query(RegionFireLossStat.processing_version)
                .filter(*filters)
                .order_by(RegionFireLossStat.created_at.desc())
                .first()
            )
            if latest_row:
                filters.append(RegionFireLossStat.processing_version == latest_row[0])

            for r in session.query(RegionFireLossStat).filter(*filters).all():
                rows_by_year[r.year] = (
                    float(r.fire_loss_ha),
                    float(r.non_fire_loss_ha),
                    float(r.total_gross_loss_ha),
                )
        except SQLAlchemyError as exc:
            raise unavailable_exc_cls(
                f"Failed querying fire loss stats for region '{canonical_id}': {exc}"
            ) from exc
        finally:
            session.close()

        has_data = len(rows_by_year) > 0
        series: List[FireLossYearStat] = []
        total_fire = 0.0
        total_gross = 0.0
        peak_year: Optional[int] = None
        peak_ha: float = -1.0

        for yr in range(year_from, year_to + 1):
            tup = rows_by_year.get(yr)
            if tup is None:
                series.append(FireLossYearStat(year=yr))
                continue
            f_ha, nf_ha, g_ha = tup
            total_fire += f_ha
            total_gross += g_ha
            if f_ha > peak_ha:
                peak_ha = f_ha
                peak_year = yr
            share = round((f_ha / g_ha) * 100.0, 2) if g_ha > 0 else 0.0
            series.append(
                FireLossYearStat(
                    year=yr,
                    fire_loss_ha=round(f_ha, 4),
                    non_fire_loss_ha=round(nf_ha, 4),
                    total_gross_loss_ha=round(g_ha, 4),
                    fire_share_pct=share,
                )
            )

        period_share = round((total_fire / total_gross) * 100.0, 2) if has_data and total_gross > 0 else None

        return FireLossStatsResponse(
            region_id=canonical_id,
            region_name=name,
            source={
                "key": "umd_fire_loss",
                "provider": "UMD / GLAD / Global Forest Watch",
                "collection": "v1.13",
                "resolution_m": 30,
                "citation": "Tyukavina et al. (2022) Frontiers in Remote Sensing 3: 825190",
            },
            canopy_threshold_pct=30,
            total_period_fire_loss_ha=round(total_fire, 4) if has_data else None,
            total_period_gross_loss_ha=round(total_gross, 4) if has_data else None,
            period_fire_share_pct=period_share,
            peak_fire_year=peak_year if has_data and peak_ha > 0 else None,
            peak_fire_loss_ha=round(peak_ha, 4) if has_data and peak_ha >= 0 else None,
            series=series,
            data_status="ready" if has_data else "pending_ingest",
        )

    def get_municipal_fire_summary(
        self,
        get_session_fn,
        mun_catalog: List[RegionSummary],
        year_from: int,
        year_to: int,
        unavailable_exc_cls,
    ) -> MunicipalFireSummaryResponse:
        session = get_session_fn()
        try:
            ds = session.query(DataSource.id).filter_by(key="umd_fire_loss").first()
            filters = [
                RegionFireLossStat.region_id != "15",
                RegionFireLossStat.year >= year_from,
                RegionFireLossStat.year <= year_to,
                RegionFireLossStat.canopy_threshold_pct == 30,
            ]
            if ds:
                filters.append(RegionFireLossStat.source_id == ds[0])
            latest_row = (
                session.query(RegionFireLossStat.processing_version)
                .filter(*filters)
                .order_by(RegionFireLossStat.created_at.desc())
                .first()
            )
            if latest_row:
                filters.append(RegionFireLossStat.processing_version == latest_row[0])

            records = (
                session.query(
                    RegionFireLossStat.region_id,
                    RegionFireLossStat.year,
                    RegionFireLossStat.fire_loss_ha,
                    RegionFireLossStat.total_gross_loss_ha,
                )
                .filter(*filters)
                .all()
            )
        except SQLAlchemyError as exc:
            raise unavailable_exc_cls(f"Failed querying municipal fire summary: {exc}") from exc
        finally:
            session.close()

        by_muni: Dict[str, Dict[str, Any]] = {}
        for region_id, yr, f_ha_dec, g_ha_dec in records:
            f_ha = float(f_ha_dec)
            g_ha = float(g_ha_dec)
            st = by_muni.setdefault(
                region_id,
                {
                    "fire_sum": 0.0,
                    "gross_sum": 0.0,
                    "peak_year": None,
                    "peak_ha": 0.0,
                    "recent_ha": 0.0,
                },
            )
            st["fire_sum"] += f_ha
            st["gross_sum"] += g_ha
            if f_ha > st["peak_ha"]:
                st["peak_ha"] = f_ha
                st["peak_year"] = yr
            if yr == year_to:
                st["recent_ha"] = f_ha

        items: List[MunicipalFireSummaryItem] = []
        any_ready = len(by_muni) > 0
        total_state_fire = 0.0
        munis_with_fire = 0

        for m in mun_catalog:
            st = by_muni.get(m.inegi_code)
            if not st:
                items.append(
                    MunicipalFireSummaryItem(
                        region_id=m.inegi_code,
                        name=m.name,
                        area_ha=m.area_ha,
                        pressure_category="nodata",
                    )
                )
                continue

            f_sum = st["fire_sum"]
            g_sum = st["gross_sum"]
            total_state_fire += f_sum
            if f_sum > 0.01:
                munis_with_fire += 1
            share = round((f_sum / g_sum) * 100.0, 2) if g_sum > 0 else 0.0

            items.append(
                MunicipalFireSummaryItem(
                    region_id=m.inegi_code,
                    name=m.name,
                    area_ha=m.area_ha,
                    fire_loss_ha=round(f_sum, 2),
                    total_gross_loss_ha=round(g_sum, 2),
                    fire_share_pct=share,
                    peak_year=st["peak_year"],
                    peak_year_ha=round(st["peak_ha"], 2) if st["peak_year"] else 0.0,
                    recent_year_ha=round(st["recent_ha"], 2),
                    pressure_category=_classify_pressure_category(f_sum),
                )
            )

        return MunicipalFireSummaryResponse(
            year_from=year_from,
            year_to=year_to,
            source={
                "key": "umd_fire_loss",
                "collection": "v1.13",
                "canopy_threshold_pct": 30,
            },
            total_state_fire_loss_ha=round(total_state_fire, 2) if any_ready else None,
            municipalities_with_fire_loss=munis_with_fire,
            items=items,
            data_status="ready" if any_ready else "pending_ingest",
        )

    async def _fetch_state_hotspots_async(
        self,
        window: str,
        municipalities_geojson: Dict[str, Any],
    ) -> Optional[Tuple[List[ThermalHotspot], str]]:
        norm_win = window if window in FIRMS_FEEDS else "7d"
        now = datetime.now(timezone.utc)

        cached = self._firms_cache.get(norm_win)
        if cached and (now - cached["timestamp"]).total_seconds() < FIRMS_CACHE_TTL_SECONDS:
            return cached["hotspots"], cached["fetched_at"]

        failed_at = self._firms_fail_cache.get(norm_win)
        if failed_at and (now - failed_at).total_seconds() < FIRMS_NEG_CACHE_TTL_SECONDS:
            return (cached["hotspots"], cached["fetched_at"]) if cached else None

        async with self._get_lock(norm_win):
            now = datetime.now(timezone.utc)
            cached = self._firms_cache.get(norm_win)
            if cached and (now - cached["timestamp"]).total_seconds() < FIRMS_CACHE_TTL_SECONDS:
                return cached["hotspots"], cached["fetched_at"]

            spatial_idx = await asyncio.to_thread(self._ensure_spatial_index, municipalities_geojson)
            feeds = FIRMS_FEEDS[norm_win]

            async def fetch_feed(sat_name: str, sensor_label: str, url: str) -> Tuple[str, str, Optional[str]]:
                try:
                    async with httpx.AsyncClient(
                        timeout=12.0,
                        follow_redirects=True,
                        headers={"User-Agent": "Probosque-FEPI-Visor/1.0"},
                    ) as client:
                        resp = await client.get(url)
                        if resp.status_code == 200 and resp.text:
                            return sat_name, sensor_label, resp.text
                except httpx.HTTPError as exc:
                    logger.warning("NASA FIRMS feed %s failed: %s", url, exc)
                return sat_name, sensor_label, None

            results = await asyncio.gather(*(fetch_feed(s, lbl, u) for s, lbl, u in feeds))
            successful_feeds = [r for r in results if r[2] is not None]
            if not successful_feeds:
                self._firms_fail_cache[norm_win] = now
                return (cached["hotspots"], cached["fetched_at"]) if cached else None

            def parse_and_clip() -> List[ThermalHotspot]:
                min_lon, min_lat, max_lon, max_lat = EDOMEX_BBOX_FILTER
                parsed: List[ThermalHotspot] = []
                seen_keys = set()

                for sat_name, sensor_label, csv_text in successful_feeds:
                    reader = csv.DictReader(io.StringIO(csv_text))
                    for row in reader:
                        try:
                            lat = float(row["latitude"])
                            lon = float(row["longitude"])
                        except (KeyError, ValueError, TypeError):
                            continue

                        if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
                            continue

                        acq_date = (row.get("acq_date") or "").strip()
                        acq_time_raw = (row.get("acq_time") or "").strip()
                        dedup_key = (sat_name, round(lat, 4), round(lon, 4), acq_date, acq_time_raw)
                        if dedup_key in seen_keys:
                            continue

                        pt = Point(lon, lat)
                        matched_code: Optional[str] = None
                        matched_name: Optional[str] = None
                        for code, m_name, (bx0, by0, bx1, by1), prep_geom in spatial_idx:
                            if bx0 <= lon <= bx1 and by0 <= lat <= by1 and prep_geom.contains(pt):
                                matched_code = code
                                matched_name = m_name
                                break

                        if not matched_code or not matched_name:
                            continue

                        seen_keys.add(dedup_key)
                        frp_val = 0.0
                        try:
                            frp_val = round(float(row.get("frp") or 0.0), 2)
                        except ValueError:
                            frp_val = 0.0

                        bright_raw = row.get("bright_ti4") or row.get("brightness") or "0"
                        try:
                            bright_val = round(float(bright_raw), 1)
                        except ValueError:
                            bright_val = 0.0

                        daynight = (row.get("daynight") or "D").strip().upper()
                        if daynight not in ("D", "N"):
                            daynight = "D"

                        conf = _normalize_confidence(row.get("confidence") or "")
                        hid = f"{sat_name.lower()}-{acq_date}-{acq_time_raw.zfill(4)}-{len(parsed) + 1}"

                        parsed.append(
                            ThermalHotspot(
                                id=hid,
                                latitude=round(lat, 5),
                                longitude=round(lon, 5),
                                region_id=matched_code,
                                municipality_name=matched_name,
                                acq_date=acq_date,
                                acq_time_utc=_format_acq_time_utc(acq_time_raw),
                                daynight=daynight,
                                satellite=sat_name,
                                sensor=sensor_label,
                                confidence=conf,
                                frp_mw=frp_val,
                                brightness_k=bright_val,
                            )
                        )

                parsed.sort(key=lambda h: (h.acq_date, h.acq_time_utc, h.frp_mw), reverse=True)
                return parsed

            hotspots = await asyncio.to_thread(parse_and_clip)
            fetched_iso = now.isoformat()
            self._firms_cache[norm_win] = {
                "hotspots": hotspots,
                "fetched_at": fetched_iso,
                "timestamp": now,
            }
            self._firms_fail_cache.pop(norm_win, None)
            return hotspots, fetched_iso

    async def get_active_fires_async(
        self,
        window: str,
        region_detail: RegionDetail,
        municipalities_geojson: Dict[str, Any],
    ) -> ActiveFiresResponse:
        norm_win = window if window in FIRMS_FEEDS else "7d"
        canonical_id = region_detail.inegi_code
        region_name = region_detail.name

        fetched = await self._fetch_state_hotspots_async(norm_win, municipalities_geojson)
        source_meta = {
            "key": "nasa_firms",
            "provider": "NASA / LANCE / EOSDIS FIRMS",
            "sensors": ["VIIRS 375m (NOAA-20)", "VIIRS 375m (NOAA-21)", "VIIRS 375m (S-NPP)", "MODIS 1km (C6.1)"],
            "spatial_clip": "INEGI Marco Geoestadístico (dic-2023) · 125 municipios",
        }

        if fetched is None:
            return ActiveFiresResponse(
                window=norm_win,
                region_id=canonical_id,
                region_name=region_name,
                source=source_meta,
                data_status="unavailable",
            )

        all_hotspots, fetched_at = fetched
        scoped = (
            all_hotspots
            if canonical_id == "15"
            else [h for h in all_hotspots if h.region_id == canonical_id]
        )

        by_sensor: Dict[str, int] = {}
        by_date_map: Dict[str, Dict[str, float]] = {}
        by_muni_map: Dict[str, Dict[str, Any]] = {}

        for h in scoped:
            by_sensor[h.sensor] = by_sensor.get(h.sensor, 0) + 1
            d_entry = by_date_map.setdefault(h.acq_date, {"count": 0, "frp": 0.0})
            d_entry["count"] += 1
            d_entry["frp"] += h.frp_mw

        # Municipal ranking always reflects statewide context when viewing state, or scoped when municipality
        for h in all_hotspots:
            m_entry = by_muni_map.setdefault(
                h.region_id,
                {"name": h.municipality_name, "count": 0, "max_frp": 0.0},
            )
            m_entry["count"] += 1
            if h.frp_mw > m_entry["max_frp"]:
                m_entry["max_frp"] = h.frp_mw

        by_date = [
            DailyHotspotCount(
                date=dt,
                count=int(vals["count"]),
                total_frp_mw=round(vals["frp"], 2),
            )
            for dt, vals in sorted(by_date_map.items())
        ]

        by_municipality = [
            MunicipalHotspotCount(
                region_id=code,
                municipality_name=vals["name"],
                count=vals["count"],
                max_frp_mw=round(vals["max_frp"], 2),
            )
            for code, vals in sorted(
                by_muni_map.items(),
                key=lambda kv: (kv[1]["count"], kv[1]["max_frp"]),
                reverse=True,
            )
        ]

        high_conf = sum(1 for h in scoped if h.confidence == "high")
        max_frp = round(max((h.frp_mw for h in scoped), default=0.0), 2)
        tot_frp = round(sum(h.frp_mw for h in scoped), 2)

        return ActiveFiresResponse(
            window=norm_win,
            region_id=canonical_id,
            region_name=region_name,
            fetched_at=fetched_at,
            source=source_meta,
            state_total_hotspots=len(all_hotspots),
            region_hotspots_count=len(scoped),
            high_confidence_count=high_conf,
            affected_municipalities_count=len(by_muni_map),
            max_frp_mw=max_frp,
            total_frp_mw=tot_frp,
            by_sensor=by_sensor,
            by_date=by_date,
            by_municipality=by_municipality,
            hotspots=all_hotspots,
            data_status="ready",
        )

    async def get_fire_weather_async(self, region_detail: RegionDetail) -> FireWeatherResponse:
        canonical_id = region_detail.inegi_code
        region_name = region_detail.name
        lat = float(region_detail.center[0])
        lon = float(region_detail.center[1])

        now = datetime.now(timezone.utc)
        cached = self._weather_cache.get(canonical_id)
        if cached and (now - cached["timestamp"]).total_seconds() < WEATHER_CACHE_TTL_SECONDS:
            return cached["payload"]

        source_meta = {
            "key": "open_meteo",
            "provider": "Open-Meteo Weather Forecast API (IFS / GFS)",
            "license": "CC BY 4.0",
        }

        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,vapour_pressure_deficit",
            "daily": "precipitation_sum",
            "past_days": 7,
            "forecast_days": 1,
            "timezone": "America/Mexico_City",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(OPEN_METEO_URL, params=params)
                if resp.status_code != 200:
                    raise ValueError(f"HTTP {resp.status_code}")
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Open-Meteo weather query failed for %s: %s", canonical_id, exc)
            if cached:
                return cached["payload"]
            return FireWeatherResponse(
                region_id=canonical_id,
                region_name=region_name,
                latitude=lat,
                longitude=lon,
                propensity_note="Telemetría meteorológica externa no disponible temporalmente.",
                source=source_meta,
                data_status="unavailable",
            )

        curr = data.get("current") or {}
        daily = data.get("daily") or {}
        precip_list = [p for p in (daily.get("precipitation_sum") or []) if p is not None]
        precip_7d = round(float(sum(precip_list)), 2) if precip_list else None

        temp_c = float(curr["temperature_2m"]) if curr.get("temperature_2m") is not None else None
        rh_pct = float(curr["relative_humidity_pct"] if "relative_humidity_pct" in curr else curr.get("relative_humidity_2m", 0.0)) if curr.get("relative_humidity_2m") is not None else None
        wind_kmh = float(curr["wind_speed_10m"]) if curr.get("wind_speed_10m") is not None else None
        vpd_kpa = float(curr["vapour_pressure_deficit"]) if curr.get("vapour_pressure_deficit") is not None else None
        precip_now = float(curr["precipitation"]) if curr.get("precipitation") is not None else None

        prop_level: Optional[str] = None
        prop_score: Optional[int] = None
        prop_note = "Datos insuficientes para evaluar propensión meteorológica."
        if temp_c is not None and rh_pct is not None and wind_kmh is not None:
            prop_level, prop_score, prop_note = _evaluate_meteorological_propensity(
                temp_c=temp_c,
                rh_pct=rh_pct,
                wind_kmh=wind_kmh,
                vpd_kpa=vpd_kpa,
                rain_7d_mm=precip_7d,
            )

        payload = FireWeatherResponse(
            region_id=canonical_id,
            region_name=region_name,
            latitude=lat,
            longitude=lon,
            elevation_m=float(data["elevation"]) if data.get("elevation") is not None else None,
            observed_at=curr.get("time"),
            temperature_c=round(temp_c, 1) if temp_c is not None else None,
            relative_humidity_pct=round(rh_pct, 1) if rh_pct is not None else None,
            wind_speed_kmh=round(wind_kmh, 1) if wind_kmh is not None else None,
            vapour_pressure_deficit_kpa=round(vpd_kpa, 2) if vpd_kpa is not None else None,
            precipitation_mm=round(precip_now, 2) if precip_now is not None else None,
            precip_last_7d_mm=precip_7d,
            propensity_level=prop_level,
            propensity_score=prop_score,
            propensity_note=prop_note,
            source=source_meta,
            data_status="ready",
        )
        self._weather_cache[canonical_id] = {"payload": payload, "timestamp": now}
        return payload


fire_monitor_helper = FireMonitorHelper()
