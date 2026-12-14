export interface LegendClass {
  code: number;
  name_es: string;
  name_en: string;
  hex_color: string;
  is_forest: boolean;
  is_native_forest: boolean;
  is_forest_approved: boolean;
  description?: string;
}

export interface DataSourceInfo {
  key: string;
  provider: string;
  product: string;
  collection_version: string;
  asset_id: string;
  first_year: number;
  last_year: number;
  mvp_first_year: number;
  mvp_last_year: number;
  resolution_m: number;
  license: string;
  citation: string;
  methodology_url?: string;
}

export interface ForestMetadata {
  application: string;
  state_code: string;
  state_name: string;
  municipalities_count: number;
  years_available: number[];
  sources: Record<string, DataSourceInfo>;
  legend_classes: LegendClass[];
  forest_grouping_version: string;
  methodology_version: string;
  methodological_decision?: string;
}

export interface RegionSummary {
  inegi_code: string;
  cve_mun: string;
  name: string;
  area_ha: number;
  bbox: [number, number, number, number]; // [min_lon, min_lat, max_lon, max_lat]
  center: [number, number]; // [lat, lon]
}

export interface RegionDetail extends RegionSummary {
  type: 'municipality' | 'state';
  parent_code: string;
  geometry?: GeoJSON.Geometry;
}

export interface AnnualClassStat {
  code: number;
  name_es: string;
  hex_color: string;
  area_ha?: number | null;
  is_forest_approved: boolean;
  is_native_forest?: boolean;
}

export interface AnnualStatsSeries {
  year: number;
  total_forest_approved_ha?: number | null;
  native_forest_ha?: number | null;
  plantation_forest_ha?: number | null;
  nodata_area_ha?: number | null;
  valid_classified_ha?: number | null;
  classes: AnnualClassStat[];
}

export interface AnnualStatsResponse {
  region_id: string;
  region_name: string;
  indicator: string;
  unit: string;
  source: Record<string, any>;
  series: AnnualStatsSeries[];
  data_status: 'ready' | 'pending_ingest' | 'unavailable';
}

export interface LossStatsYear {
  year: number;
  gross_tree_cover_loss_ha?: number | null;
}

export interface LossStatsResponse {
  region_id: string;
  region_name: string;
  indicator: string;
  unit: string;
  source: Record<string, any>;
  canopy_threshold_pct: number;
  total_period_loss_ha?: number | null;
  scientific_disclaimer: string;
  series: LossStatsYear[];
  data_status: 'ready' | 'pending_ingest' | 'unavailable';
}

export interface TransitionCell {
  class_from: number;
  class_to: number;
  name_from: string;
  name_to: string;
  hex_from?: string;
  hex_to?: string;
  area_ha?: number | null;
  is_persistence?: boolean;
}

export interface TransitionStatsResponse {
  region_id: string;
  region_name: string;
  year_from: number;
  year_to: number;
  source: Record<string, any>;
  valid_common_area_ha?: number | null;
  excluded_nodata_ha?: number | null;
  changed_area_ha?: number | null;
  unchanged_area_ha?: number | null;
  transitions: TransitionCell[];
  data_status: 'ready' | 'pending_ingest' | 'unavailable';
}

export interface MunicipalChangeItem {
  region_id: string;
  name: string;
  forest_from_ha?: number | null;
  forest_to_ha?: number | null;
  delta_forest_ha?: number | null;
  nodata_ha: number;
  change_category: 'loss' | 'gain' | 'stable' | 'nodata';
}

export interface MunicipalChangeMapResponse {
  year_from: number;
  year_to: number;
  source: Record<string, any>;
  items: MunicipalChangeItem[];
  data_status: 'ready' | 'pending_ingest' | 'unavailable';
}

export interface LayerSpec {
  id: string;
  indicator: 'land_cover' | 'tree_cover_loss' | 'fire_loss' | 'transition' | 'transitions';
  name: string;
  year: number;
  pair_year?: number;
  tile_strategy: string;
  tile_url_template?: string | null;
  status: 'ready' | 'pending_ingest' | 'unavailable';
  legend: Array<{ code?: number; label: string; color: string }>;
}

export type BasemapMode = 'carto_dark' | 'carto_positron' | 'satellite';

export interface FireLossYearStat {
  year: number;
  fire_loss_ha?: number | null;
  non_fire_loss_ha?: number | null;
  total_gross_loss_ha?: number | null;
  fire_share_pct?: number | null;
}

export interface FireLossStatsResponse {
  region_id: string;
  region_name: string;
  indicator: string;
  unit: string;
  source: Record<string, any>;
  canopy_threshold_pct: number;
  total_period_fire_loss_ha?: number | null;
  total_period_gross_loss_ha?: number | null;
  period_fire_share_pct?: number | null;
  peak_fire_year?: number | null;
  peak_fire_loss_ha?: number | null;
  scientific_disclaimer: string;
  series: FireLossYearStat[];
  data_status: 'ready' | 'pending_ingest' | 'unavailable';
}

export interface MunicipalFireSummaryItem {
  region_id: string;
  name: string;
  area_ha: number;
  fire_loss_ha?: number | null;
  total_gross_loss_ha?: number | null;
  fire_share_pct?: number | null;
  peak_year?: number | null;
  peak_year_ha?: number | null;
  recent_year_ha?: number | null;
  pressure_category: 'very_high' | 'high' | 'moderate' | 'low' | 'none' | 'nodata';
}

export interface MunicipalFireSummaryResponse {
  year_from: number;
  year_to: number;
  source: Record<string, any>;
  total_state_fire_loss_ha?: number | null;
  municipalities_with_fire_loss: number;
  items: MunicipalFireSummaryItem[];
  data_status: 'ready' | 'pending_ingest' | 'unavailable';
}

export interface ThermalHotspot {
  id: string;
  latitude: number;
  longitude: number;
  region_id: string;
  municipality_name: string;
  acq_date: string;
  acq_time_utc: string;
  daynight: 'D' | 'N';
  satellite: string;
  sensor: string;
  confidence: 'high' | 'nominal' | 'low';
  frp_mw: number;
  brightness_k: number;
}

export interface DailyHotspotCount {
  date: string;
  count: number;
  total_frp_mw: number;
}

export interface MunicipalHotspotCount {
  region_id: string;
  municipality_name: string;
  count: number;
  max_frp_mw: number;
}

export interface ActiveFiresResponse {
  window: '24h' | '48h' | '7d';
  region_id: string;
  region_name: string;
  fetched_at?: string | null;
  source: Record<string, any>;
  scientific_disclaimer: string;
  state_total_hotspots: number;
  region_hotspots_count: number;
  high_confidence_count: number;
  affected_municipalities_count: number;
  max_frp_mw: number;
  total_frp_mw: number;
  by_sensor: Record<string, number>;
  by_date: DailyHotspotCount[];
  by_municipality: MunicipalHotspotCount[];
  hotspots: ThermalHotspot[];
  data_status: 'ready' | 'unavailable';
}

export interface FireWeatherResponse {
  region_id: string;
  region_name: string;
  latitude: number;
  longitude: number;
  elevation_m?: number | null;
  observed_at?: string | null;
  temperature_c?: number | null;
  relative_humidity_pct?: number | null;
  wind_speed_kmh?: number | null;
  vapour_pressure_deficit_kpa?: number | null;
  precipitation_mm?: number | null;
  precip_last_7d_mm?: number | null;
  propensity_level?: 'extreme' | 'high' | 'moderate' | 'low' | null;
  propensity_score?: number | null;
  propensity_note: string;
  source: Record<string, any>;
  data_status: 'ready' | 'unavailable';
}
