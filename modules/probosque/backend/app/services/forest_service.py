import asyncio
import json
import logging
import pathlib
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
import httpx
import yaml
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SyncSessionLocal
from app.models.forest import (
    GeoRegion,
    DataSource,
    LandCoverClass,
    RasterProduct,
    RegionYearStat,
    RegionTransitionStat,
    RegionLossStat,
)
from app.schemas.forest import (
    ForestMetadataResponse,
    DataSourceInfo,
    LegendClass,
    RegionSummary,
    RegionDetail,
    AnnualStatsResponse,
    AnnualStatsSeries,
    AnnualClassStat,
    LossStatsResponse,
    LossStatsYear,
    TransitionCell,
    TransitionStatsResponse,
    MunicipalChangeItem,
    MunicipalChangeMapResponse,
    LayerSpec,
    FireLossStatsResponse,
    MunicipalFireSummaryResponse,
    ActiveFiresResponse,
    FireWeatherResponse,
)
from app.services.hansen_tile_renderer import HansenTileRenderer
from app.services.fire_service import fire_monitor_helper

logger = logging.getLogger(__name__)


class ForestServiceUnavailableError(Exception):
    """Raised when the underlying database or required persistence store is unreachable."""
    pass


class ForestRegionNotFoundError(Exception):
    """Raised when a requested region_id does not exist in official INEGI Marco Geoestadistico."""
    pass


MVP_MIN_YEAR = 2010
MVP_MAX_YEAR = 2025
POSITIVE_TILE_CACHE_TTL_SECONDS = 21600  # 6 hours
NEGATIVE_TILE_CACHE_TTL_SECONDS = 60     # 60 seconds
MAX_RASTER_TOKEN_AGE_SECONDS = 86400     # 24 hours

MAPBIOMAS_API_BASE = "https://prd.plataforma.mapbiomas.org/api/v1/mexico"
DEFAULT_LAND_COVER_KEYS: Tuple[str, str] = (
    "coverage-copy-w8f1s6_coverage-6r9buk",
    "coverage-rzcej2",
)
DEFAULT_TRANSITIONS_KEYS: Tuple[str, str] = (
    "coverage-copy-w8f1s6_coverage-6r9buk_transitions-0dirpk",
    "coverage-copy-w8f1s6_coverage-6r9buk_transitions-0dirpk",
)

MAPBIOMAS_TRANSITION_LEGEND = [
    {"code": 5, "label": "Pérdida / conversión de bosque o área natural", "color": "#F59E0B"},
    {"code": 1, "label": "Recuperación hacia bosque o área natural", "color": "#00E5A0"},
    {"code": 4, "label": "Ganancia de plantación forestal", "color": "#A78BFA"},
    {"code": 2, "label": "Ganancia de cuerpos de agua", "color": "#38BDF8"},
    {"code": 3, "label": "Reducción de cuerpos de agua", "color": "#FB923C"},
]

HANSEN_LOSS_LEGEND = [
    {"label": "Pérdida temprana (2010–2014)", "color": "#f59e0b"},
    {"label": "Pérdida intermedia (2015–2019)", "color": "#ea580c"},
    {"label": "Pérdida reciente (2020–2025)", "color": "#dc2626"},
]

UMD_FIRE_LOSS_LEGEND = [
    {"label": "Incendio forestal (2010–2014)", "color": "#f59e0b"},
    {"label": "Incendio forestal (2015–2019)", "color": "#ea580c"},
    {"label": "Incendio forestal reciente (2020–2025)", "color": "#dc2626"},
]


class ForestService:
    def __init__(self):
        # Resolve module and repo directories
        self.module_dir = pathlib.Path(__file__).resolve().parent.parent.parent.parent
        self.base_dir = self.module_dir.parent.parent if self.module_dir.parent.name == "modules" else self.module_dir

        # Resolve config dir: custom setting -> module/repo pipelines/configs -> /pipelines/configs -> app/configs
        if settings.CONFIG_DIR and pathlib.Path(settings.CONFIG_DIR).exists():
            self.config_dir = pathlib.Path(settings.CONFIG_DIR)
        elif (self.module_dir / "pipelines" / "configs").exists():
            self.config_dir = self.module_dir / "pipelines" / "configs"
        elif (self.base_dir / "pipelines" / "configs").exists():
            self.config_dir = self.base_dir / "pipelines" / "configs"
        elif pathlib.Path("/pipelines/configs").exists():
            self.config_dir = pathlib.Path("/pipelines/configs")
        else:
            self.config_dir = pathlib.Path(__file__).resolve().parent.parent / "configs"

        # Resolve data dir: custom setting -> volume /data/inegi -> base_dir/data/inegi -> app/data/inegi
        if settings.DATA_DIR and pathlib.Path(settings.DATA_DIR).exists():
            self.data_dir = pathlib.Path(settings.DATA_DIR)
        elif (self.base_dir / "data" / "probosque" / "inegi").exists():
            self.data_dir = self.base_dir / "data" / "probosque" / "inegi"
        elif (self.base_dir / "data" / "inegi").exists():
            self.data_dir = self.base_dir / "data" / "inegi"
        elif pathlib.Path("/data/inegi").exists():
            self.data_dir = pathlib.Path("/data/inegi")
        else:
            self.data_dir = pathlib.Path(__file__).resolve().parent.parent / "data" / "inegi"

        self.hansen_renderer = HansenTileRenderer(self.data_dir.parent)
        self.fire_renderer = HansenTileRenderer(
            self.data_dir.parent,
            filename="edomex_fire_loss_v1_13_t30.npz",
            epoch_colors={
                "early": (245, 158, 11, 240),
                "mid": (234, 88, 12, 245),
                "recent": (220, 38, 38, 252),
            },
        )

        self._metadata_cache: Optional[ForestMetadataResponse] = None
        self._catalog_cache: Optional[List[RegionSummary]] = None
        self._feature_map: Dict[str, Dict[str, Any]] = {}
        self._geojson_cache: Dict[str, Dict[str, Any]] = {}
        self._tile_cache: Dict[Any, Dict[str, Any]] = {}
        self._tile_failure_cache: Dict[Any, datetime] = {}
        self._tile_locks: Dict[Any, asyncio.Lock] = {}
        self._mapbiomas_keys: Dict[str, Tuple[str, str]] = {
            "land_cover": DEFAULT_LAND_COVER_KEYS,
            "transitions": DEFAULT_TRANSITIONS_KEYS,
        }

    def _get_tile_lock(self, key: Any) -> asyncio.Lock:
        lock = self._tile_locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._tile_locks[key] = lock
        return lock

    def _load_configs(self):
        if self._metadata_cache is not None:
            return

        sources_file = self.config_dir / "data_sources.yaml"
        classes_file = self.config_dir / "edomex_forest_classes.yaml"

        sources_data = {}
        if sources_file.exists():
            sources_data = yaml.safe_load(sources_file.read_text(encoding="utf-8")).get("sources", {})

        legend_data = {}
        if classes_file.exists():
            legend_data = yaml.safe_load(classes_file.read_text(encoding="utf-8"))

        legend_classes = [
            LegendClass(
                code=c["code"],
                name_es=c["name_es"],
                name_en=c["name_en"],
                hex_color=c["hex_color"],
                is_forest=c["is_forest"],
                is_native_forest=c.get("is_native_forest", False),
                is_forest_approved=c.get("is_forest_approved", False),
                description=c.get("description"),
            )
            for c in legend_data.get("classes", [])
        ]

        sources_map = {}
        for k, v in sources_data.items():
            is_vector = k.startswith("inegi")
            sources_map[k] = DataSourceInfo(
                key=v.get("key", k),
                provider=v.get("provider", ""),
                product=v.get("product", ""),
                collection_version=v.get("collection_version", v.get("version", "1.0")),
                asset_id=v.get("asset_id", ""),
                first_year=v.get("first_year", 2023 if is_vector else MVP_MIN_YEAR),
                last_year=v.get("last_year", 2023 if is_vector else MVP_MAX_YEAR),
                mvp_first_year=v.get("mvp_first_year", MVP_MIN_YEAR),
                mvp_last_year=v.get("mvp_last_year", MVP_MAX_YEAR),
                resolution_m=float(v.get("resolution_m", 0.0 if is_vector else 30.0)),
                license=v.get("license", ""),
                citation=v.get("citation", ""),
                methodology_url=v.get("methodology_url"),
            )

        years = list(range(MVP_MIN_YEAR, MVP_MAX_YEAR + 1))

        self._metadata_cache = ForestMetadataResponse(
            years_available=years,
            sources=sources_map,
            legend_classes=legend_classes,
            forest_grouping_version=legend_data.get("forest_grouping_version", "probosque-v1.0"),
            methodological_decision=legend_data.get("methodological_decision"),
        )

    def get_metadata(self) -> ForestMetadataResponse:
        self._load_configs()
        return self._metadata_cache

    def get_municipalities(self) -> List[RegionSummary]:
        if self._catalog_cache is not None:
            return self._catalog_cache

        catalog_path = self.data_dir / "edomex_municipios_catalog.json"
        if not catalog_path.exists():
            return []

        raw_list = json.loads(catalog_path.read_text(encoding="utf-8"))
        self._catalog_cache = [
            RegionSummary(
                inegi_code=item["inegi_code"],
                cve_mun=item["cve_mun"],
                name=item["name"],
                area_ha=item["area_ha"],
                bbox=item["bbox"],
                center=item["center"],
            )
            for item in raw_list
        ]
        return self._catalog_cache

    def get_state_summary(self) -> RegionSummary:
        state_geojson = self.get_state_geojson(simplified=True)
        props = state_geojson["features"][0]["properties"] if state_geojson.get("features") else {}
        return RegionSummary(
            inegi_code="15",
            cve_mun="000",
            name="Estado de México",
            area_ha=props.get("area_ha", 2235175.16),
            bbox=props.get("bbox", [-100.6131, 18.3669, -98.5969, 20.2859]),
            center=[19.35, -99.65],
        )

    def get_regions(self, region_type: Optional[str] = "municipality") -> List[RegionSummary]:
        normalized = (region_type or "municipality").lower().strip()
        if normalized == "state":
            return [self.get_state_summary()]
        if normalized == "all":
            return [self.get_state_summary(), *self.get_municipalities()]
        return self.get_municipalities()

    def get_region_detail(self, region_id: str) -> Optional[RegionDetail]:
        # Check if region is state
        if region_id in ["15", "MEX", "edomex"]:
            state_geojson = self.get_state_geojson(simplified=True)
            if not state_geojson or not state_geojson.get("features"):
                return None
            f = state_geojson["features"][0]
            p = f["properties"]
            return RegionDetail(
                inegi_code="15",
                cve_mun="000",
                name="Estado de México",
                area_ha=p.get("area_ha", 2235175.16),
                bbox=p.get("bbox", [-100.6131, 18.3669, -98.5969, 20.2859]),
                center=[19.35, -99.65],
                type="state",
                parent_code="MEX",
                geometry=f.get("geometry"),
            )

        # Municipality
        mun_list = self.get_municipalities()
        match = next((m for m in mun_list if m.inegi_code == region_id or m.cve_mun == region_id), None)
        if not match:
            return None

        # Load geometry from GeoJSON
        if not self._feature_map:
            geojson = self.get_municipalities_geojson(simplified=True)
            for feat in geojson.get("features", []):
                code = feat.get("properties", {}).get("inegi_code")
                if code:
                    self._feature_map[code] = feat

        feat = self._feature_map.get(match.inegi_code)
        geom = feat.get("geometry") if feat else None

        return RegionDetail(
            inegi_code=match.inegi_code,
            cve_mun=match.cve_mun,
            name=match.name,
            area_ha=match.area_ha,
            bbox=match.bbox,
            center=match.center,
            type="municipality",
            parent_code="15",
            geometry=geom,
        )

    def _resolve_region_or_raise(self, region_id: str) -> RegionDetail:
        detail = self.get_region_detail(region_id)
        if detail is None:
            raise ForestRegionNotFoundError(
                f"Region '{region_id}' not found in official INEGI Marco Geoestadístico."
            )
        return detail

    def get_state_geojson(self, simplified: bool = True) -> Dict[str, Any]:
        cache_key = f"state:{simplified}"
        if cache_key in self._geojson_cache:
            return self._geojson_cache[cache_key]

        fname = "edomex_state_simplified.geojson" if simplified else "edomex_state.geojson"
        path = self.data_dir / fname
        if not path.exists():
            path = self.data_dir / "edomex_state.geojson"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            self._geojson_cache[cache_key] = payload
            return payload
        return {"type": "FeatureCollection", "features": []}

    def get_municipalities_geojson(self, simplified: bool = True) -> Dict[str, Any]:
        cache_key = f"municipalities:{simplified}"
        if cache_key in self._geojson_cache:
            return self._geojson_cache[cache_key]

        fname = "edomex_125_municipios_simplified.geojson" if simplified else "edomex_125_municipios.geojson"
        path = self.data_dir / fname
        if not path.exists():
            path = self.data_dir / "edomex_125_municipios.geojson"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            self._geojson_cache[cache_key] = payload
            return payload
        return {"type": "FeatureCollection", "features": []}

    def _get_db_session(self) -> Session:
        try:
            return SyncSessionLocal()
        except SQLAlchemyError as exc:
            raise ForestServiceUnavailableError(f"Unable to initialize database session: {exc}") from exc

    def _latest_processing_version(self, session: Session, model, *filters) -> Optional[str]:
        row = (
            session.query(model.processing_version)
            .filter(*filters)
            .order_by(model.created_at.desc())
            .first()
        )
        return row[0] if row else None

    def get_annual_stats(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> AnnualStatsResponse:
        self._load_configs()
        region_detail = self._resolve_region_or_raise(region_id)
        canonical_id = region_detail.inegi_code
        name = region_detail.name

        clamped_from = max(MVP_MIN_YEAR, year_from)
        clamped_to = min(MVP_MAX_YEAR, year_to)

        db_stats_by_year: Dict[int, Dict[int, float]] = {}
        session = self._get_db_session()
        try:
            ds = session.query(DataSource.id).filter_by(key="mapbiomas_mexico").first()
            base_filters = [
                RegionYearStat.region_id == canonical_id,
                RegionYearStat.year >= clamped_from,
                RegionYearStat.year <= clamped_to,
            ]
            if ds:
                base_filters.append(RegionYearStat.source_id == ds[0])
            latest_ver = self._latest_processing_version(session, RegionYearStat, *base_filters)
            if latest_ver:
                base_filters.append(RegionYearStat.processing_version == latest_ver)

            records = session.query(RegionYearStat).filter(*base_filters).all()
            for r in records:
                if r.year not in db_stats_by_year:
                    db_stats_by_year[r.year] = {}
                db_stats_by_year[r.year][r.class_code] = float(r.area_ha)
        except SQLAlchemyError as exc:
            raise ForestServiceUnavailableError(
                f"Failed querying annual stats for region '{canonical_id}': {exc}"
            ) from exc
        finally:
            session.close()

        has_data = len(db_stats_by_year) > 0
        series = []

        for y in range(clamped_from, clamped_to + 1):
            year_data = db_stats_by_year.get(y)
            classes = []
            forest_ha_sum = 0.0
            native_ha_sum = 0.0
            plantation_ha_sum = 0.0
            nodata_ha_sum = 0.0
            classified_ha_sum = 0.0

            for c in self._metadata_cache.legend_classes:
                if year_data is not None and c.code in year_data:
                    ha = year_data[c.code]
                    classes.append(
                        AnnualClassStat(
                            code=c.code,
                            name_es=c.name_es,
                            hex_color=c.hex_color,
                            area_ha=ha,
                            is_forest_approved=c.is_forest_approved,
                            is_native_forest=c.is_native_forest,
                        )
                    )
                    if c.code == 27:
                        nodata_ha_sum += ha
                    else:
                        classified_ha_sum += ha
                    if c.is_forest_approved:
                        forest_ha_sum += ha
                        if c.is_native_forest:
                            native_ha_sum += ha
                        else:
                            plantation_ha_sum += ha
                else:
                    classes.append(
                        AnnualClassStat(
                            code=c.code,
                            name_es=c.name_es,
                            hex_color=c.hex_color,
                            area_ha=0.0 if year_data is not None else None,
                            is_forest_approved=c.is_forest_approved,
                            is_native_forest=c.is_native_forest,
                        )
                    )

            series.append(
                AnnualStatsSeries(
                    year=y,
                    total_forest_approved_ha=round(forest_ha_sum, 4) if year_data is not None else None,
                    native_forest_ha=round(native_ha_sum, 4) if year_data is not None else None,
                    plantation_forest_ha=round(plantation_ha_sum, 4) if year_data is not None else None,
                    nodata_area_ha=round(nodata_ha_sum, 4) if year_data is not None else None,
                    valid_classified_ha=round(classified_ha_sum, 4) if year_data is not None else None,
                    classes=classes,
                )
            )

        return AnnualStatsResponse(
            region_id=canonical_id,
            region_name=name,
            indicator="land_cover_area_by_class",
            unit="ha",
            source={
                "key": "mapbiomas_mexico",
                "collection": "1.0",
                "resolution_m": 30,
            },
            series=series,
            data_status="ready" if has_data else "pending_ingest",
        )

    async def get_annual_stats_async(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> AnnualStatsResponse:
        return await asyncio.to_thread(self.get_annual_stats, region_id, year_from, year_to)

    def get_loss_stats(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> LossStatsResponse:
        region_detail = self._resolve_region_or_raise(region_id)
        canonical_id = region_detail.inegi_code
        name = region_detail.name

        clamped_from = max(MVP_MIN_YEAR, year_from)
        clamped_to = min(MVP_MAX_YEAR, year_to)

        loss_by_year: Dict[int, float] = {}
        session = self._get_db_session()
        try:
            ds = session.query(DataSource.id).filter_by(key="hansen_gfc").first()
            base_filters = [
                RegionLossStat.region_id == canonical_id,
                RegionLossStat.year >= clamped_from,
                RegionLossStat.year <= clamped_to,
                RegionLossStat.canopy_threshold_pct == 30,
            ]
            if ds:
                base_filters.append(RegionLossStat.source_id == ds[0])
            latest_ver = self._latest_processing_version(session, RegionLossStat, *base_filters)
            if latest_ver:
                base_filters.append(RegionLossStat.processing_version == latest_ver)

            rows = session.query(RegionLossStat).filter(*base_filters).all()
            for r in rows:
                loss_by_year[r.year] = float(r.gross_loss_ha)
        except SQLAlchemyError as exc:
            raise ForestServiceUnavailableError(
                f"Failed querying tree cover loss stats for region '{canonical_id}': {exc}"
            ) from exc
        finally:
            session.close()

        has_data = len(loss_by_year) > 0
        series = [
            LossStatsYear(
                year=y,
                gross_tree_cover_loss_ha=round(loss_by_year[y], 4) if y in loss_by_year else None,
            )
            for y in range(clamped_from, clamped_to + 1)
        ]
        total_loss = round(sum(loss_by_year.values()), 4) if has_data else None

        return LossStatsResponse(
            region_id=canonical_id,
            region_name=name,
            indicator="gross_tree_cover_loss",
            unit="ha",
            source={
                "key": "hansen_gfc",
                "collection": "v1.13",
                "resolution_m": 30,
            },
            canopy_threshold_pct=30,
            total_period_loss_ha=total_loss,
            series=series,
            data_status="ready" if has_data else "pending_ingest",
        )

    async def get_loss_stats_async(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> LossStatsResponse:
        return await asyncio.to_thread(self.get_loss_stats, region_id, year_from, year_to)

    def get_transition_stats(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> TransitionStatsResponse:
        self._load_configs()
        region_detail = self._resolve_region_or_raise(region_id)
        canonical_id = region_detail.inegi_code
        name = region_detail.name

        class_lookup = {c.code: c for c in self._metadata_cache.legend_classes}

        session = self._get_db_session()
        try:
            ds = session.query(DataSource.id).filter_by(key="mapbiomas_mexico").first()
            base_filters = [
                RegionTransitionStat.region_id == canonical_id,
                RegionTransitionStat.year_from == year_from,
                RegionTransitionStat.year_to == year_to,
            ]
            if ds:
                base_filters.append(RegionTransitionStat.source_id == ds[0])
            latest_ver = self._latest_processing_version(session, RegionTransitionStat, *base_filters)
            if latest_ver:
                base_filters.append(RegionTransitionStat.processing_version == latest_ver)

            rows = (
                session.query(RegionTransitionStat)
                .filter(*base_filters)
                .order_by(RegionTransitionStat.area_ha.desc())
                .all()
            )
        except SQLAlchemyError as exc:
            raise ForestServiceUnavailableError(
                f"Failed querying transition stats for region '{canonical_id}': {exc}"
            ) from exc
        finally:
            session.close()

        if not rows:
            return TransitionStatsResponse(
                region_id=canonical_id,
                region_name=name,
                year_from=year_from,
                year_to=year_to,
                source={"key": "mapbiomas_mexico", "collection": "1.0"},
                valid_common_area_ha=None,
                excluded_nodata_ha=None,
                changed_area_ha=None,
                unchanged_area_ha=None,
                transitions=[],
                data_status="pending_ingest",
            )

        transitions: List[TransitionCell] = []
        changed_sum = 0.0
        unchanged_sum = 0.0
        valid_common_ha = float(rows[0].valid_common_area_ha or 0.0)
        excluded_nodata_ha = float(rows[0].excluded_nodata_ha or 0.0)

        for r in rows:
            if r.class_from == 27 or r.class_to == 27:
                continue
            area_val = float(r.area_ha)
            c_from_meta = class_lookup.get(r.class_from)
            c_to_meta = class_lookup.get(r.class_to)
            persistence = r.class_from == r.class_to
            if persistence:
                unchanged_sum += area_val
            else:
                changed_sum += area_val

            transitions.append(
                TransitionCell(
                    class_from=r.class_from,
                    class_to=r.class_to,
                    name_from=c_from_meta.name_es if c_from_meta else f"Clase {r.class_from}",
                    name_to=c_to_meta.name_es if c_to_meta else f"Clase {r.class_to}",
                    hex_from=c_from_meta.hex_color if c_from_meta else "#6B8B78",
                    hex_to=c_to_meta.hex_color if c_to_meta else "#6B8B78",
                    area_ha=round(area_val, 4),
                    is_persistence=persistence,
                )
            )

        if valid_common_ha <= 0:
            valid_common_ha = changed_sum + unchanged_sum
        elif unchanged_sum == 0.0 and valid_common_ha > changed_sum:
            unchanged_sum = max(0.0, valid_common_ha - changed_sum)

        return TransitionStatsResponse(
            region_id=canonical_id,
            region_name=name,
            year_from=year_from,
            year_to=year_to,
            source={"key": "mapbiomas_mexico", "collection": "1.0"},
            valid_common_area_ha=round(valid_common_ha, 4),
            excluded_nodata_ha=round(excluded_nodata_ha, 4),
            changed_area_ha=round(changed_sum, 4),
            unchanged_area_ha=round(unchanged_sum, 4),
            transitions=transitions,
            data_status="ready",
        )

    async def get_transition_stats_async(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> TransitionStatsResponse:
        return await asyncio.to_thread(self.get_transition_stats, region_id, year_from, year_to)

    def get_municipal_changes(
        self, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> MunicipalChangeMapResponse:
        self._load_configs()
        approved_codes = {c.code for c in self._metadata_cache.legend_classes if c.is_forest_approved}
        mun_catalog = self.get_municipalities()

        session = self._get_db_session()
        try:
            ds = session.query(DataSource.id).filter_by(key="mapbiomas_mexico").first()
            base_filters = [
                RegionYearStat.region_id != "15",
                RegionYearStat.year.in_([year_from, year_to]),
            ]
            if ds:
                base_filters.append(RegionYearStat.source_id == ds[0])
            latest_ver = self._latest_processing_version(session, RegionYearStat, *base_filters)
            if latest_ver:
                base_filters.append(RegionYearStat.processing_version == latest_ver)

            records = (
                session.query(
                    RegionYearStat.region_id,
                    RegionYearStat.year,
                    RegionYearStat.class_code,
                    RegionYearStat.area_ha,
                )
                .filter(*base_filters)
                .all()
            )
        except SQLAlchemyError as exc:
            raise ForestServiceUnavailableError(f"Failed querying municipal changes: {exc}") from exc
        finally:
            session.close()

        by_muni: Dict[str, Dict[str, Any]] = {}
        for region_id, year_val, class_code, area_ha in records:
            entry = by_muni.setdefault(
                region_id,
                {
                    "from_ha": 0.0,
                    "to_ha": 0.0,
                    "has_from": False,
                    "has_to": False,
                    "nodata_from": 0.0,
                    "nodata_to": 0.0,
                },
            )
            val = float(area_ha)
            if year_val == year_from:
                entry["has_from"] = True
                if class_code in approved_codes:
                    entry["from_ha"] += val
                elif class_code == 27:
                    entry["nodata_from"] += val
            elif year_val == year_to:
                entry["has_to"] = True
                if class_code in approved_codes:
                    entry["to_ha"] += val
                elif class_code == 27:
                    entry["nodata_to"] += val

        items: List[MunicipalChangeItem] = []
        any_ready = False
        for m in mun_catalog:
            st = by_muni.get(m.inegi_code)
            nodata_ha = max(st["nodata_from"], st["nodata_to"]) if st else 0.0
            if not st or not st["has_from"] or not st["has_to"]:
                items.append(
                    MunicipalChangeItem(
                        region_id=m.inegi_code,
                        name=m.name,
                        forest_from_ha=None,
                        forest_to_ha=None,
                        delta_forest_ha=None,
                        nodata_ha=round(nodata_ha, 2),
                        change_category="nodata",
                    )
                )
                continue

            any_ready = True
            delta = st["to_ha"] - st["from_ha"]
            if delta < -5.0:
                cat = "loss"
            elif delta > 5.0:
                cat = "gain"
            else:
                cat = "stable"

            items.append(
                MunicipalChangeItem(
                    region_id=m.inegi_code,
                    name=m.name,
                    forest_from_ha=round(st["from_ha"], 2),
                    forest_to_ha=round(st["to_ha"], 2),
                    delta_forest_ha=round(delta, 2),
                    nodata_ha=round(nodata_ha, 2),
                    change_category=cat,
                )
            )

        return MunicipalChangeMapResponse(
            year_from=year_from,
            year_to=year_to,
            source={"key": "mapbiomas_mexico", "collection": "1.0", "grouping": "probosque-v1.0"},
            items=items,
            data_status="ready" if any_ready else "pending_ingest",
        )

    async def get_municipal_changes_async(
        self, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> MunicipalChangeMapResponse:
        return await asyncio.to_thread(self.get_municipal_changes, year_from, year_to)

    def _persist_raster_tile_url(self, year: int, live_url: str, now: datetime) -> None:
        session = self._get_db_session()
        try:
            rps = (
                session.query(RasterProduct)
                .filter_by(indicator="land_cover", year=year, region_scope="15")
                .all()
            )
            for rp in rps:
                rp.tile_url_template = live_url
                rp.status = "ready"
                rp.produced_at = now
            session.commit()
        except SQLAlchemyError:
            session.rollback()
        finally:
            session.close()

    def _get_fresh_db_raster_product(
        self, indicator: str, year: int, now: datetime
    ) -> Optional[Dict[str, str]]:
        session = self._get_db_session()
        try:
            rp = (
                session.query(RasterProduct)
                .filter_by(indicator=indicator, year=year, region_scope="15", status="ready")
                .order_by(RasterProduct.produced_at.desc())
                .first()
            )
            if rp and rp.tile_url_template:
                # Permanent self-hosted tiles never expire after 24h
                if rp.tile_strategy == "local_xyz" or rp.tile_url_template.startswith("/"):
                    return {
                        "tile_url_template": rp.tile_url_template,
                        "tile_strategy": rp.tile_strategy,
                    }
                produced = rp.produced_at
                if produced is not None:
                    if produced.tzinfo is None:
                        produced = produced.replace(tzinfo=timezone.utc)
                    if (now - produced).total_seconds() <= MAX_RASTER_TOKEN_AGE_SECONDS:
                        return {
                            "tile_url_template": rp.tile_url_template,
                            "tile_strategy": rp.tile_strategy,
                        }
            return None
        except SQLAlchemyError as exc:
            raise ForestServiceUnavailableError(
                f"Failed querying raster products for {indicator} {year}: {exc}"
            ) from exc
        finally:
            session.close()

    async def _discover_mapbiomas_keys_async(
        self, client: httpx.AsyncClient, headers: Dict[str, str]
    ) -> Dict[str, Tuple[str, str]]:
        """
        Queries MapBiomas Mexico public legends endpoint to discover active (subthemeKey, legendKey)
        pairs when MapBiomas rotates collection identifiers (e.g. Collection 1.0 -> 1.1).
        """
        discovered: Dict[str, Tuple[str, str]] = {}
        try:
            resp = await client.get(f"{MAPBIOMAS_API_BASE}/legends?limit=50", headers=headers)
            if resp.status_code != 200:
                return discovered
            legends = resp.json().get("legends", [])
        except (httpx.HTTPError, ValueError, AttributeError):
            return discovered

        for leg in legends:
            if not isinstance(leg, dict):
                continue
            legend_key = leg.get("key")
            subtheme_key = (leg.get("subtheme") or {}).get("key")
            if not legend_key or not subtheme_key:
                continue
            sub_lower = subtheme_key.lower()
            names = " ".join(str(v).lower() for v in (leg.get("name") or {}).values())

            if "transitions" not in discovered and ("transition" in sub_lower or "transici" in names):
                discovered["transitions"] = (subtheme_key, legend_key)
                continue

            if (
                "land_cover" not in discovered
                and "coverage" in sub_lower
                and not any(tok in sub_lower for tok in ("stable", "transition", "number_of"))
                and ("coverage" in names or "cobertura" in names or leg.get("order") == 0)
            ):
                discovered["land_cover"] = (subtheme_key, legend_key)

        if discovered:
            self._mapbiomas_keys.update(discovered)
        return discovered

    async def _fetch_live_tile_url_async(self, year: int) -> Optional[str]:
        """
        Asynchronously fetches or returns cached live Earth Engine XYZ tile URL template from MapBiomas México API.
        Uses per-year asyncio.Lock, a 6-hour positive cache, and a 60-second negative cache.
        """
        now = datetime.now(timezone.utc)
        cached = self._tile_cache.get(year)
        if cached and (now - cached["timestamp"]).total_seconds() < POSITIVE_TILE_CACHE_TTL_SECONDS:
            return cached["url"]

        failed_at = self._tile_failure_cache.get(year)
        if failed_at and (now - failed_at).total_seconds() < NEGATIVE_TILE_CACHE_TTL_SECONDS:
            return None

        async with self._get_tile_lock(year):
            now = datetime.now(timezone.utc)
            cached = self._tile_cache.get(year)
            if cached and (now - cached["timestamp"]).total_seconds() < POSITIVE_TILE_CACHE_TTL_SECONDS:
                return cached["url"]

            failed_at = self._tile_failure_cache.get(year)
            if failed_at and (now - failed_at).total_seconds() < NEGATIVE_TILE_CACHE_TTL_SECONDS:
                return None

            leaf_pixels = [88, 89, 3, 5, 66, 45, 11, 15, 36, 19, 9, 21, 24, 25, 33, 34, 27]
            query = "&".join([f"pixelValue={v}" for v in leaf_pixels])
            headers = {"tenant-id": "mapbiomas", "User-Agent": "Probosque-FEPI-Visor/1.0"}

            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    subtheme_key, legend_key = self._mapbiomas_keys["land_cover"]
                    url = (
                        f"{MAPBIOMAS_API_BASE}/maps/map"
                        f"?subthemeKey={subtheme_key}&legendKey={legend_key}&year={year}&{query}"
                    )
                    resp = await client.get(url, headers=headers)
                    if resp.status_code == 404:
                        discovered = await self._discover_mapbiomas_keys_async(client, headers)
                        new_keys = discovered.get("land_cover")
                        if new_keys and new_keys != (subtheme_key, legend_key):
                            subtheme_key, legend_key = new_keys
                            url = (
                                f"{MAPBIOMAS_API_BASE}/maps/map"
                                f"?subthemeKey={subtheme_key}&legendKey={legend_key}&year={year}&{query}"
                            )
                            resp = await client.get(url, headers=headers)
                    if resp.status_code == 200:
                        data = resp.json()
                        live_url = data.get("url")
                        if live_url:
                            self._tile_cache[year] = {"url": live_url, "timestamp": now}
                            self._tile_failure_cache.pop(year, None)
                            try:
                                await asyncio.to_thread(self._persist_raster_tile_url, year, live_url, now)
                            except ForestServiceUnavailableError:
                                pass
                            return live_url
            except (httpx.HTTPError, ValueError):
                pass

            self._tile_failure_cache[year] = now
            return None

    async def _fetch_live_transition_tile_url_async(self, year_from: int, year_to: int) -> Optional[str]:
        """
        Fetches official 30m pixel-level MapBiomas transition tiles for (year_from -> year_to) (HU-VIS-11).
        """
        cache_key: Tuple[str, int, int] = ("transitions", year_from, year_to)
        now = datetime.now(timezone.utc)
        cached = self._tile_cache.get(cache_key)
        if cached and (now - cached["timestamp"]).total_seconds() < POSITIVE_TILE_CACHE_TTL_SECONDS:
            return cached["url"]

        failed_at = self._tile_failure_cache.get(cache_key)
        if failed_at and (now - failed_at).total_seconds() < NEGATIVE_TILE_CACHE_TTL_SECONDS:
            return None

        async with self._get_tile_lock(cache_key):
            now = datetime.now(timezone.utc)
            cached = self._tile_cache.get(cache_key)
            if cached and (now - cached["timestamp"]).total_seconds() < POSITIVE_TILE_CACHE_TTL_SECONDS:
                return cached["url"]

            headers = {"tenant-id": "mapbiomas", "User-Agent": "Probosque-FEPI-Visor/1.0"}

            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    subtheme_key, legend_key = self._mapbiomas_keys["transitions"]
                    url = (
                        f"{MAPBIOMAS_API_BASE}/maps/map"
                        f"?subthemeKey={subtheme_key}&legendKey={legend_key}"
                        f"&year={year_from}&year={year_to}&pixelValue=1&pixelValue=2&pixelValue=3&pixelValue=4&pixelValue=5"
                    )
                    resp = await client.get(url, headers=headers)
                    if resp.status_code == 404:
                        discovered = await self._discover_mapbiomas_keys_async(client, headers)
                        new_keys = discovered.get("transitions")
                        if new_keys and new_keys != (subtheme_key, legend_key):
                            subtheme_key, legend_key = new_keys
                            url = (
                                f"{MAPBIOMAS_API_BASE}/maps/map"
                                f"?subthemeKey={subtheme_key}&legendKey={legend_key}"
                                f"&year={year_from}&year={year_to}&pixelValue=1&pixelValue=2&pixelValue=3&pixelValue=4&pixelValue=5"
                            )
                            resp = await client.get(url, headers=headers)
                    if resp.status_code == 200:
                        live_url = resp.json().get("url")
                        if live_url:
                            self._tile_cache[cache_key] = {"url": live_url, "timestamp": now}
                            self._tile_failure_cache.pop(cache_key, None)
                            return live_url
            except (httpx.HTTPError, ValueError):
                pass

            self._tile_failure_cache[cache_key] = now
            return None

    @staticmethod
    def _recolor_transition_tile_png(raw_png: bytes, diff_filter: str = "all") -> bytes:
        """
        Remaps MapBiomas raw transition RGB colors (#ff0000, #06ff00, #3facff, #ffa500, #8a2be2)
        onto a refined high-contrast, colorblind-safe diff palette (amber-gold loss vs mint-emerald gain)
        and optionally filters to only 'loss' or 'gain' pixels so unchanged terrain stays transparent.
        """
        from io import BytesIO
        import numpy as np
        from PIL import Image

        img = Image.open(BytesIO(raw_png)).convert("RGBA")
        arr = np.array(img, dtype=np.uint8)
        alpha = arr[:, :, 3] > 0
        if not np.any(alpha):
            return raw_png

        r = arr[:, :, 0].astype(np.int16)
        g = arr[:, :, 1].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)

        # Classify against MapBiomas canonical transition RGBs with small JPEG/compression tolerance
        is_loss = alpha & (r >= 200) & (g <= 60) & (b <= 60)                # #ff0000 -> pixelValue 5
        is_recovery = alpha & (r <= 60) & (g >= 200) & (b <= 60)            # #06ff00 -> pixelValue 1
        is_water_gain = alpha & (r <= 110) & (g >= 130) & (b >= 200)        # #3facff -> pixelValue 2
        is_water_loss = alpha & (r >= 200) & (g >= 120) & (g <= 210) & (b <= 60)  # #ffa500 -> pixelValue 3
        is_plantation = alpha & (r >= 100) & (r <= 185) & (g <= 90) & (b >= 180)  # #8a2be2 -> pixelValue 4

        out = np.zeros_like(arr)
        mode = (diff_filter or "all").lower().strip()

        if mode in ("all", "loss"):
            out[is_loss] = (245, 158, 11, 245)          # #F59E0B amber-gold loss
            out[is_water_loss] = (251, 146, 60, 235)    # #FB923C warm orange water reduction
        if mode in ("all", "gain"):
            out[is_recovery] = (0, 229, 160, 245)       # #00E5A0 vivid mint-emerald recovery
            out[is_plantation] = (167, 139, 250, 235)   # #A78BFA soft violet plantation gain
            out[is_water_gain] = (56, 189, 248, 235)    # #38BDF8 sky blue water gain

        buf = BytesIO()
        Image.fromarray(out, mode="RGBA").save(buf, format="PNG", optimize=False)
        return buf.getvalue()

    async def render_transition_diff_tile_async(
        self, year_from: int, year_to: int, z: int, x: int, y: int, diff_filter: str = "all"
    ) -> Optional[bytes]:
        upstream_template = await self._fetch_live_transition_tile_url_async(year_from, year_to)
        if not upstream_template:
            return None
        tile_url = (
            upstream_template.replace("{z}", str(z))
            .replace("{x}", str(x))
            .replace("{y}", str(y))
        )
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(tile_url)
                if resp.status_code != 200 or not resp.content:
                    return None
                return await asyncio.to_thread(self._recolor_transition_tile_png, resp.content, diff_filter)
        except httpx.HTTPError:
            return None

    async def render_hansen_tile_async(self, year: int, z: int, x: int, y: int) -> Optional[bytes]:
        return await asyncio.to_thread(self.hansen_renderer.render_tile, year, z, x, y)

    async def render_fire_loss_tile_async(self, year: int, z: int, x: int, y: int) -> Optional[bytes]:
        return await asyncio.to_thread(self.fire_renderer.render_tile, year, z, x, y)

    async def render_fire_overlay_async(
        self,
        year_from: int,
        year_to: int,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        width: int = 960,
        height: int = 780,
    ) -> Optional[bytes]:
        return await asyncio.to_thread(
            self.fire_renderer.render_bbox_overlay,
            year_from,
            year_to,
            min_lon,
            min_lat,
            max_lon,
            max_lat,
            width,
            height,
        )

    def get_fire_loss_stats(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> FireLossStatsResponse:
        region_detail = self._resolve_region_or_raise(region_id)
        clamped_from = max(MVP_MIN_YEAR, year_from)
        clamped_to = min(MVP_MAX_YEAR, year_to)
        return fire_monitor_helper.get_fire_loss_stats(
            get_session_fn=self._get_db_session,
            region_detail=region_detail,
            year_from=clamped_from,
            year_to=clamped_to,
            unavailable_exc_cls=ForestServiceUnavailableError,
        )

    async def get_fire_loss_stats_async(
        self, region_id: str, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> FireLossStatsResponse:
        return await asyncio.to_thread(self.get_fire_loss_stats, region_id, year_from, year_to)

    def get_municipal_fire_summary(
        self, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> MunicipalFireSummaryResponse:
        clamped_from = max(MVP_MIN_YEAR, year_from)
        clamped_to = min(MVP_MAX_YEAR, year_to)
        return fire_monitor_helper.get_municipal_fire_summary(
            get_session_fn=self._get_db_session,
            mun_catalog=self.get_municipalities(),
            year_from=clamped_from,
            year_to=clamped_to,
            unavailable_exc_cls=ForestServiceUnavailableError,
        )

    async def get_municipal_fire_summary_async(
        self, year_from: int = MVP_MIN_YEAR, year_to: int = MVP_MAX_YEAR
    ) -> MunicipalFireSummaryResponse:
        return await asyncio.to_thread(self.get_municipal_fire_summary, year_from, year_to)

    async def get_active_fires_async(
        self, window: str = "7d", region_id: str = "15"
    ) -> ActiveFiresResponse:
        region_detail = await asyncio.to_thread(self._resolve_region_or_raise, region_id)
        mun_geojson = await asyncio.to_thread(self.get_municipalities_geojson, False)
        if not mun_geojson.get("features"):
            mun_geojson = await asyncio.to_thread(self.get_municipalities_geojson, True)
        return await fire_monitor_helper.get_active_fires_async(
            window=window,
            region_detail=region_detail,
            municipalities_geojson=mun_geojson,
        )

    async def get_fire_weather_async(self, region_id: str = "15") -> FireWeatherResponse:
        region_detail = await asyncio.to_thread(self._resolve_region_or_raise, region_id)
        return await fire_monitor_helper.get_fire_weather_async(region_detail)

    async def get_layers_async(
        self,
        indicator: Optional[str] = None,
        year: Optional[int] = None,
        pair_year: Optional[int] = None,
        diff_filter: str = "all",
    ) -> List[LayerSpec]:
        self._load_configs()
        target_year = year if year is not None else MVP_MAX_YEAR
        if target_year < MVP_MIN_YEAR or target_year > MVP_MAX_YEAR:
            raise ValueError(f"Year must be within official MVP range ({MVP_MIN_YEAR}-{MVP_MAX_YEAR}).")

        now = datetime.now(timezone.utc)
        layers: List[LayerSpec] = []

        if indicator is None or indicator == "land_cover":
            tile_url: Optional[str] = None
            layer_status = "unavailable"
            tile_strategy = "xyz"

            live_tile_url = await self._fetch_live_tile_url_async(target_year)
            if live_tile_url:
                tile_url = live_tile_url
                layer_status = "ready"
            else:
                try:
                    db_rp = await asyncio.to_thread(self._get_fresh_db_raster_product, "land_cover", target_year, now)
                    if db_rp:
                        tile_url = db_rp["tile_url_template"]
                        tile_strategy = db_rp["tile_strategy"]
                        layer_status = "ready"
                    else:
                        layer_status = "unavailable"
                except ForestServiceUnavailableError:
                    if indicator == "land_cover":
                        raise
                    layer_status = "unavailable"

            legend_items = [
                {"code": c.code, "label": c.name_es, "color": c.hex_color}
                for c in self._metadata_cache.legend_classes
            ]

            layers.append(
                LayerSpec(
                    id=f"land_cover_{target_year}",
                    indicator="land_cover",
                    name=f"Cobertura y Uso del Suelo {target_year} (MapBiomas Col. 1.0)",
                    year=target_year,
                    tile_strategy=tile_strategy,
                    tile_url_template=tile_url,
                    status=layer_status,
                    legend=legend_items,
                )
            )

        if indicator is None or indicator == "tree_cover_loss":
            hansen_rp: Optional[Dict[str, str]] = None
            hansen_status = "pending_ingest"
            try:
                hansen_rp = await asyncio.to_thread(
                    self._get_fresh_db_raster_product, "tree_cover_loss", target_year, now
                )
                if hansen_rp:
                    hansen_status = "ready"
            except ForestServiceUnavailableError:
                if indicator == "tree_cover_loss":
                    raise
                hansen_status = "unavailable"

            # Fallback to permanent self-hosted raster if present on disk
            if not hansen_rp and hansen_status != "unavailable" and self.hansen_renderer.is_available():
                hansen_rp = {
                    "tile_url_template": f"/api/v1/forest/tiles/tree-cover-loss/{target_year}/{{z}}/{{x}}/{{y}}.png",
                    "tile_strategy": "local_xyz",
                }
                hansen_status = "ready"

            layers.append(
                LayerSpec(
                    id=f"hansen_loss_{target_year}",
                    indicator="tree_cover_loss",
                    name=f"Pérdida Bruta de Cobertura Arbórea {target_year} (Hansen v1.13)",
                    year=target_year,
                    tile_strategy=hansen_rp["tile_strategy"] if hansen_rp else "xyz",
                    tile_url_template=hansen_rp["tile_url_template"] if hansen_rp else None,
                    status=hansen_status,
                    legend=HANSEN_LOSS_LEGEND,
                )
            )

        if indicator in ("transitions", "transition"):
            from_yr = pair_year if pair_year is not None else MVP_MIN_YEAR
            if from_yr >= target_year:
                raise ValueError("pair_year (year_from) must be strictly less than year (year_to).")

            normalized_filter = diff_filter if diff_filter in ("all", "loss", "gain") else "all"
            trans_url = await self._fetch_live_transition_tile_url_async(from_yr, target_year)
            proxied_url = (
                f"/api/v1/forest/tiles/transitions/{from_yr}/{target_year}/{{z}}/{{x}}/{{y}}.png?filter={normalized_filter}"
                if trans_url
                else None
            )
            legend = (
                [item for item in MAPBIOMAS_TRANSITION_LEGEND if item["code"] in (5, 3)]
                if normalized_filter == "loss"
                else [item for item in MAPBIOMAS_TRANSITION_LEGEND if item["code"] in (1, 4, 2)]
                if normalized_filter == "gain"
                else MAPBIOMAS_TRANSITION_LEGEND
            )
            layers.append(
                LayerSpec(
                    id=f"transitions_{from_yr}_{target_year}_{normalized_filter}",
                    indicator="transitions",
                    name=f"Diferencia de Cobertura {from_yr}→{target_year} (MapBiomas Col. 1.0)",
                    year=target_year,
                    pair_year=from_yr,
                    tile_strategy="local_xyz",
                    tile_url_template=proxied_url,
                    status="ready" if proxied_url else "unavailable",
                    legend=legend,
                )
            )

        if indicator == "fire_loss":
            fire_rp: Optional[Dict[str, str]] = None
            fire_status = "pending_ingest"
            try:
                fire_rp = await asyncio.to_thread(
                    self._get_fresh_db_raster_product, "fire_loss", target_year, now
                )
                if fire_rp:
                    fire_status = "ready"
            except ForestServiceUnavailableError:
                raise

            if not fire_rp and self.fire_renderer.is_available():
                fire_rp = {
                    "tile_url_template": f"/api/v1/forest/tiles/fire-loss/{target_year}/{{z}}/{{x}}/{{y}}.png",
                    "tile_strategy": "local_xyz",
                }
                fire_status = "ready"

            layers.append(
                LayerSpec(
                    id=f"umd_fire_loss_{target_year}",
                    indicator="fire_loss",
                    name=f"Pérdida Arbórea por Incendios Forestales {target_year} (UMD/GLAD v1.13)",
                    year=target_year,
                    tile_strategy=fire_rp["tile_strategy"] if fire_rp else "local_xyz",
                    tile_url_template=fire_rp["tile_url_template"] if fire_rp else None,
                    status=fire_status,
                    legend=UMD_FIRE_LOSS_LEGEND,
                )
            )

        return layers


forest_service = ForestService()
