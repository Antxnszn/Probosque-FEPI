from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class LegendClass(BaseModel):
    code: int
    name_es: str
    name_en: str
    hex_color: str
    is_forest: bool
    is_native_forest: bool
    is_forest_approved: bool
    description: Optional[str] = None


class DataSourceInfo(BaseModel):
    key: str
    provider: str
    product: str
    collection_version: str
    asset_id: str
    first_year: int
    last_year: int
    mvp_first_year: int
    mvp_last_year: int
    resolution_m: float
    license: str
    citation: str
    methodology_url: Optional[str] = None


class ForestMetadataResponse(BaseModel):
    application: str = "Probosque Visor Forestal Multitemporal"
    state_code: str = "15"
    state_name: str = "Estado de México"
    municipalities_count: int = 125
    years_available: List[int]
    sources: Dict[str, DataSourceInfo]
    legend_classes: List[LegendClass]
    forest_grouping_version: str
    methodology_version: str = "PROBOSQUE-VF-1.0"
    methodological_decision: Optional[str] = None


class RegionSummary(BaseModel):
    inegi_code: str
    cve_mun: str
    name: str
    area_ha: float
    bbox: List[float] = Field(..., description="[min_lon, min_lat, max_lon, max_lat]")
    center: List[float] = Field(..., description="[lat, lon]")


class RegionDetail(RegionSummary):
    type: str = "municipality"
    parent_code: str = "15"
    geometry: Optional[Dict[str, Any]] = None


class AnnualClassStat(BaseModel):
    code: int
    name_es: str
    hex_color: str
    area_ha: Optional[float] = None
    is_forest_approved: bool
    is_native_forest: bool = False


class AnnualStatsSeries(BaseModel):
    year: int
    total_forest_approved_ha: Optional[float] = None
    native_forest_ha: Optional[float] = None
    plantation_forest_ha: Optional[float] = None
    nodata_area_ha: Optional[float] = None
    valid_classified_ha: Optional[float] = None
    classes: List[AnnualClassStat]


class AnnualStatsResponse(BaseModel):
    region_id: str
    region_name: str
    indicator: str = "land_cover_area_by_class"
    unit: str = "ha"
    source: Dict[str, Any]
    series: List[AnnualStatsSeries]
    data_status: str  # "ready" | "pending_ingest" | "unavailable"


class LossStatsYear(BaseModel):
    year: int
    gross_tree_cover_loss_ha: Optional[float] = None


class LossStatsResponse(BaseModel):
    region_id: str
    region_name: str
    indicator: str = "gross_tree_cover_loss"
    unit: str = "ha"
    source: Dict[str, Any]
    canopy_threshold_pct: int = 30
    total_period_loss_ha: Optional[float] = None
    scientific_disclaimer: str = (
        "La pérdida bruta de cobertura arbórea (Hansen) mide perturbaciones del dosel arbóreo "
        "y NO equivale automáticamente a deforestación permanente ni cambio de uso de suelo."
    )
    series: List[LossStatsYear]
    data_status: str


class TransitionCell(BaseModel):
    class_from: int
    class_to: int
    name_from: str
    name_to: str
    hex_from: str = "#6B8B78"
    hex_to: str = "#6B8B78"
    area_ha: Optional[float] = None
    is_persistence: bool = False


class TransitionStatsResponse(BaseModel):
    region_id: str
    region_name: str
    year_from: int
    year_to: int
    source: Dict[str, Any]
    valid_common_area_ha: Optional[float] = None
    excluded_nodata_ha: Optional[float] = None
    changed_area_ha: Optional[float] = None
    unchanged_area_ha: Optional[float] = None
    transitions: List[TransitionCell]
    data_status: str


class MunicipalChangeItem(BaseModel):
    region_id: str
    name: str
    forest_from_ha: Optional[float] = None
    forest_to_ha: Optional[float] = None
    delta_forest_ha: Optional[float] = None
    nodata_ha: float = 0.0
    change_category: str  # "loss" | "gain" | "stable" | "nodata"


class MunicipalChangeMapResponse(BaseModel):
    year_from: int
    year_to: int
    source: Dict[str, Any]
    items: List[MunicipalChangeItem]
    data_status: str


class LayerSpec(BaseModel):
    id: str
    indicator: str
    name: str
    year: int
    pair_year: Optional[int] = None
    tile_strategy: str
    tile_url_template: Optional[str] = None
    status: str
    legend: List[Dict[str, Any]]


class FireLossYearStat(BaseModel):
    year: int
    fire_loss_ha: Optional[float] = None
    non_fire_loss_ha: Optional[float] = None
    total_gross_loss_ha: Optional[float] = None
    fire_share_pct: Optional[float] = None


class FireLossStatsResponse(BaseModel):
    region_id: str
    region_name: str
    indicator: str = "tree_cover_loss_from_fires"
    unit: str = "ha"
    source: Dict[str, Any]
    canopy_threshold_pct: int = 30
    total_period_fire_loss_ha: Optional[float] = None
    total_period_gross_loss_ha: Optional[float] = None
    period_fire_share_pct: Optional[float] = None
    peak_fire_year: Optional[int] = None
    peak_fire_loss_ha: Optional[float] = None
    scientific_disclaimer: str = (
        "La pérdida de cobertura arbórea por incendios (UMD/GLAD v1.13, Tyukavina et al., 2022) "
        "cuantifica perturbaciones del dosel (>= 30%) cuyo agente directo fue el fuego. No incluye "
        "incendios superficiales de pastizal o sotobosque que no abrieron el dosel arbóreo ni equivale "
        "automáticamente a cambio permanente de uso del suelo."
    )
    series: List[FireLossYearStat]
    data_status: str  # "ready" | "pending_ingest" | "unavailable"


class MunicipalFireSummaryItem(BaseModel):
    region_id: str
    name: str
    area_ha: float
    fire_loss_ha: Optional[float] = None
    total_gross_loss_ha: Optional[float] = None
    fire_share_pct: Optional[float] = None
    peak_year: Optional[int] = None
    peak_year_ha: Optional[float] = None
    recent_year_ha: Optional[float] = None
    pressure_category: str  # "very_high" | "high" | "moderate" | "low" | "none" | "nodata"


class MunicipalFireSummaryResponse(BaseModel):
    year_from: int
    year_to: int
    source: Dict[str, Any]
    total_state_fire_loss_ha: Optional[float] = None
    municipalities_with_fire_loss: int = 0
    items: List[MunicipalFireSummaryItem]
    data_status: str


class ThermalHotspot(BaseModel):
    id: str
    latitude: float
    longitude: float
    region_id: str
    municipality_name: str
    acq_date: str
    acq_time_utc: str
    daynight: str  # "D" | "N"
    satellite: str
    sensor: str
    confidence: str  # "high" | "nominal" | "low"
    frp_mw: float
    brightness_k: float


class DailyHotspotCount(BaseModel):
    date: str
    count: int
    total_frp_mw: float


class MunicipalHotspotCount(BaseModel):
    region_id: str
    municipality_name: str
    count: int
    max_frp_mw: float


class ActiveFiresResponse(BaseModel):
    window: str  # "24h" | "48h" | "7d"
    region_id: str
    region_name: str
    fetched_at: Optional[str] = None
    source: Dict[str, Any]
    scientific_disclaimer: str = (
        "Una anomalía térmica satelital (punto de calor NASA FIRMS VIIRS 375 m / MODIS 1 km) detecta "
        "radiación infrarroja activa en superficie al paso del satélite y puede corresponder a incendio "
        "forestal, quema agropecuaria o fuente térmica industrial; requiere verificación en campo."
    )
    state_total_hotspots: int = 0
    region_hotspots_count: int = 0
    high_confidence_count: int = 0
    affected_municipalities_count: int = 0
    max_frp_mw: float = 0.0
    total_frp_mw: float = 0.0
    by_sensor: Dict[str, int] = Field(default_factory=dict)
    by_date: List[DailyHotspotCount] = Field(default_factory=list)
    by_municipality: List[MunicipalHotspotCount] = Field(default_factory=list)
    hotspots: List[ThermalHotspot] = Field(default_factory=list)
    data_status: str  # "ready" | "unavailable"


class FireWeatherResponse(BaseModel):
    region_id: str
    region_name: str
    latitude: float
    longitude: float
    elevation_m: Optional[float] = None
    observed_at: Optional[str] = None
    temperature_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    vapour_pressure_deficit_kpa: Optional[float] = None
    precipitation_mm: Optional[float] = None
    precip_last_7d_mm: Optional[float] = None
    propensity_level: Optional[str] = None  # "extreme" | "high" | "moderate" | "low"
    propensity_score: Optional[int] = None
    propensity_note: str = ""
    source: Dict[str, Any]
    data_status: str  # "ready" | "unavailable"
