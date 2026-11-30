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
