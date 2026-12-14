import type {
  ForestMetadata,
  RegionSummary,
  RegionDetail,
  AnnualStatsResponse,
  LossStatsResponse,
  TransitionStatsResponse,
  MunicipalChangeMapResponse,
  LayerSpec,
  FireLossStatsResponse,
  MunicipalFireSummaryResponse,
  ActiveFiresResponse,
  FireWeatherResponse,
} from '../types/forest';

const API_BASE = '/api/v1/forest';

async function safeFetchJson<T>(url: string): Promise<T | null> {
  try {
    const res = await fetch(url);
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return (await res.json()) as T;
    }
  } catch (err) {
    console.warn(`Fetch error for ${url}:`, err);
  }
  return null;
}

export async function fetchForestMetadata(): Promise<ForestMetadata> {
  const data = await safeFetchJson<ForestMetadata>(`${API_BASE}/metadata`);
  if (data) return data;

  // Fallback defaults for standalone client testing
  return {
    application: 'Probosque Visor Forestal Multitemporal',
    state_code: '15',
    state_name: 'Estado de México',
    municipalities_count: 125,
    years_available: Array.from({ length: 16 }, (_, i) => 2010 + i),
    sources: {
      mapbiomas_mexico: {
        key: 'mapbiomas_mexico',
        provider: 'Iniciativa MapBiomas México (IPN, WRI México, et al.)',
        product: 'Colección 1.0 — Cobertura y Uso del Suelo',
        collection_version: '1.0',
        asset_id: 'projects/mapbiomas-mexico/assets/LAND-COVER/COLLECTION-1/GENERAL/classification-ft/MEX_integration_natstable_lagunas_ft_v1',
        first_year: 1985,
        last_year: 2025,
        mvp_first_year: 2010,
        mvp_last_year: 2025,
        resolution_m: 30,
        license: 'CC BY 4.0',
        citation: 'Iniciativa MapBiomas México, Colección 1.0 de la Cobertura y Uso del Suelo (1985-2025), accesible a través de https://mexico.mapbiomas.org',
        methodology_url: 'https://mexico.mapbiomas.org/iniciativas-y-productos/metodologia-mapbiomas/vision-general/',
      },
      hansen_gfc: {
        key: 'hansen_gfc',
        provider: 'Hansen / UMD / GLAD / Google',
        product: 'Global Forest Change v1.13 (2000-2025)',
        collection_version: 'v1.13',
        asset_id: 'UMD/hansen/global_forest_change_2025_v1_13',
        first_year: 2000,
        last_year: 2025,
        mvp_first_year: 2010,
        mvp_last_year: 2025,
        resolution_m: 30,
        license: 'CC BY 4.0',
        citation: 'Hansen, M. C., et al. (2013). High-Resolution Global Maps of 21st-Century Forest Cover Change. Science 342: 850–53.',
        methodology_url: 'https://developers.google.com/earth-engine/datasets/catalog/UMD_hansen_global_forest_change_2025_v1_13',
      },
      inegi_marco_geoestadistico: {
        key: 'inegi_mg',
        provider: 'Instituto Nacional de Estadística y Geografía (INEGI)',
        product: 'Marco Geoestadístico',
        collection_version: 'Diciembre 2023',
        asset_id: '794551067314',
        first_year: 2023,
        last_year: 2023,
        mvp_first_year: 2010,
        mvp_last_year: 2025,
        resolution_m: 30,
        license: 'Términos de Libre Uso MX / Datos Abiertos',
        citation: 'INEGI, Marco Geoestadístico, diciembre 2023',
        methodology_url: 'https://www.inegi.org.mx/temas/mg/',
      },
      esri_basemaps: {
        key: 'esri_basemaps',
        provider: 'Esri ArcGIS Online (Maxar, Earthstar Geographics, HERE, Garmin, OpenStreetMap)',
        product: 'World Imagery, World Dark Gray Base y World Light Gray Base',
        collection_version: '2025',
        asset_id: 'ArcGIS/Rest/Services/World_Imagery',
        first_year: 2010,
        last_year: 2025,
        mvp_first_year: 2010,
        mvp_last_year: 2025,
        resolution_m: 1,
        license: 'Esri Master License Agreement / ODbL',
        citation: 'Esri, Maxar, Earthstar Geographics, HERE, Garmin, © OpenStreetMap contributors',
      },
      umd_fire_loss: {
        key: 'umd_fire_loss',
        provider: 'UMD / GLAD / Global Forest Watch',
        product: 'Tree Cover Loss Due to Fires v1.13 (2001-2025)',
        collection_version: 'v1.13',
        asset_id: 'umd_tree_cover_loss_from_fires/v1.13/tcd_30',
        first_year: 2001,
        last_year: 2025,
        mvp_first_year: 2010,
        mvp_last_year: 2025,
        resolution_m: 30,
        license: 'CC BY 4.0',
        citation: 'Tyukavina, A., Potapov, P., Hansen, M. C., et al. (2022). Frontiers in Remote Sensing 3: 825190.',
      },
      nasa_firms: {
        key: 'nasa_firms',
        provider: 'NASA / LANCE / EOSDIS FIRMS',
        product: 'Active Fire / Thermal Anomalies (VIIRS 375 m & MODIS C6.1 1 km)',
        collection_version: 'C2 / C6.1 NRT',
        asset_id: 'FIRMS/VIIRS_C2_MODIS_C6_1_Central_America',
        first_year: 2012,
        last_year: 2025,
        mvp_first_year: 2010,
        mvp_last_year: 2025,
        resolution_m: 375,
        license: 'NASA Earthdata Open Data Policy',
        citation: 'NASA FIRMS VIIRS 375 m & MODIS Active Fire Products, https://firms.modaps.eosdis.nasa.gov',
      },
    },
    legend_classes: [
      { code: 88, name_es: 'Bosque templado', name_en: 'Temperate forest', hex_color: '#329c5a', is_forest: true, is_native_forest: true, is_forest_approved: true },
      { code: 89, name_es: 'Selva seca / Bosque tropical seco', name_en: 'Tropical dry forest', hex_color: '#6bd46c', is_forest: true, is_native_forest: true, is_forest_approved: true },
      { code: 3, name_es: 'Bosque húmedo tropical / Selva húmeda', name_en: 'Tropical humid forest', hex_color: '#1f8d49', is_forest: true, is_native_forest: true, is_forest_approved: true },
      { code: 9, name_es: 'Plantación forestal', name_en: 'Forest plantation', hex_color: '#7a5900', is_forest: true, is_native_forest: false, is_forest_approved: true },
      { code: 5, name_es: 'Manglar', name_en: 'Mangrove', hex_color: '#04381d', is_forest: true, is_native_forest: true, is_forest_approved: false },
      { code: 66, name_es: 'Matorrales', name_en: 'Shrublands', hex_color: '#a89358', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 45, name_es: 'Sabana y pastizal natural / Pastizal alpino', name_en: 'Savanna and natural grassland', hex_color: '#807a40', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 15, name_es: 'Pastizal cultivado / Ganadero', name_en: 'Cultivated grassland', hex_color: '#edde8e', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 19, name_es: 'Agricultura anual', name_en: 'Annual crop', hex_color: '#c27ba0', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 36, name_es: 'Cultivo perenne', name_en: 'Perennial crop', hex_color: '#d082de', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 24, name_es: 'Área urbana y construida', name_en: 'Urban and built-up area', hex_color: '#d4271e', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 25, name_es: 'Otras áreas no vegetadas', name_en: 'Other non-vegetated areas', hex_color: '#db4d4f', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 33, name_es: 'Cuerpos de agua (río, presa, lago)', name_en: 'River, lake or ocean', hex_color: '#2532e4', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 34, name_es: 'Nieve y hielo permanente', name_en: 'Ice and permanent snow', hex_color: '#93dfe6', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 11, name_es: 'Humedal o zona inundable', name_en: 'Flooded', hex_color: '#519799', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 21, name_es: 'Mosaico de usos', name_en: 'Mosaic of land uses', hex_color: '#ffefc3', is_forest: false, is_native_forest: false, is_forest_approved: false },
      { code: 27, name_es: 'No observado', name_en: 'Not observed', hex_color: '#ffffff', is_forest: false, is_native_forest: false, is_forest_approved: false },
    ],
    forest_grouping_version: 'probosque-v1.0',
    methodology_version: 'PROBOSQUE-VF-1.0',
    methodological_decision:
      'La agrupación Cobertura Forestal Aprobada (probosque-v1.0) integra bosque templado (88), selva seca (89), bosque húmedo tropical (3) y plantación forestal no nativa (9) bajo la jurisdicción del Estado de México.',
  };
}

export async function fetchMunicipalities(): Promise<RegionSummary[]> {
  const data = await safeFetchJson<RegionSummary[]>(`${API_BASE}/regions?type=municipality`);
  if (data && data.length > 0) return data;

  // Fallback to static public json
  const staticRes = await fetch('/data/edomex_municipios_catalog.json');
  if (!staticRes.ok) {
    throw new Error(`No se pudo cargar el catálogo municipal (HTTP ${staticRes.status})`);
  }
  return await staticRes.json();
}

export async function fetchRegionDetail(regionId: string): Promise<RegionDetail | null> {
  return await safeFetchJson<RegionDetail>(`${API_BASE}/regions/${regionId}`);
}

export async function fetchStateGeoJSON(): Promise<GeoJSON.FeatureCollection> {
  const data = await safeFetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/geojson/state?simplified=true`);
  if (data && data.features && data.features.length > 0) return data;

  const staticRes = await fetch('/data/edomex_state_simplified.geojson');
  if (!staticRes.ok) {
    throw new Error(`No se pudo cargar el perímetro estatal (HTTP ${staticRes.status})`);
  }
  return await staticRes.json();
}

export async function fetchMunicipalitiesGeoJSON(): Promise<GeoJSON.FeatureCollection> {
  const data = await safeFetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/geojson/municipalities?simplified=true`);
  if (data && data.features && data.features.length > 0) return data;

  const staticRes = await fetch('/data/edomex_125_municipios_simplified.geojson');
  if (!staticRes.ok) {
    throw new Error(`No se pudo cargar la cartografía municipal (HTTP ${staticRes.status})`);
  }
  return await staticRes.json();
}

export async function fetchAnnualStats(
  regionId: string,
  fromYear: number = 2010,
  toYear: number = 2025,
  signal?: AbortSignal
): Promise<AnnualStatsResponse> {
  try {
    const res = await fetch(`${API_BASE}/stats/annual?region_id=${regionId}&from=${fromYear}&to=${toYear}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /stats/annual error', err);
  }

  return {
    region_id: regionId,
    region_name: regionId === '15' ? 'Estado de México' : regionId,
    indicator: 'land_cover_area_by_class',
    unit: 'ha',
    source: { key: 'mapbiomas_mexico', collection: '1.0' },
    series: [],
    data_status: 'unavailable',
  };
}

export async function fetchLossStats(
  regionId: string,
  fromYear: number = 2010,
  toYear: number = 2025,
  signal?: AbortSignal
): Promise<LossStatsResponse> {
  try {
    const res = await fetch(`${API_BASE}/stats/loss?region_id=${regionId}&from=${fromYear}&to=${toYear}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /stats/loss error', err);
  }

  return {
    region_id: regionId,
    region_name: regionId === '15' ? 'Estado de México' : regionId,
    indicator: 'gross_tree_cover_loss',
    unit: 'ha',
    source: { key: 'hansen_gfc', collection: 'v1.13' },
    canopy_threshold_pct: 30,
    scientific_disclaimer:
      'La pérdida bruta de cobertura arbórea (Hansen) mide perturbaciones del dosel arbóreo y NO equivale automáticamente a deforestación permanente ni cambio de uso de suelo.',
    series: [],
    data_status: 'unavailable',
  };
}

export async function fetchTransitionStats(
  regionId: string,
  fromYear: number = 2010,
  toYear: number = 2025,
  signal?: AbortSignal
): Promise<TransitionStatsResponse> {
  try {
    const res = await fetch(`${API_BASE}/stats/transitions?region_id=${regionId}&from=${fromYear}&to=${toYear}`, {
      signal,
    });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /stats/transitions error', err);
  }

  return {
    region_id: regionId,
    region_name: regionId === '15' ? 'Estado de México' : regionId,
    year_from: fromYear,
    year_to: toYear,
    source: { key: 'mapbiomas_mexico', collection: '1.0' },
    transitions: [],
    data_status: 'unavailable',
  };
}

export async function fetchMunicipalChanges(
  fromYear: number = 2010,
  toYear: number = 2025,
  signal?: AbortSignal
): Promise<MunicipalChangeMapResponse> {
  try {
    const res = await fetch(`${API_BASE}/stats/municipal-changes?from=${fromYear}&to=${toYear}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /stats/municipal-changes error', err);
  }

  return {
    year_from: fromYear,
    year_to: toYear,
    source: { key: 'mapbiomas_mexico', collection: '1.0' },
    items: [],
    data_status: 'unavailable',
  };
}

export async function fetchLayers(
  year: number = 2025,
  options?: { indicator?: string; pairYear?: number; diffFilter?: 'all' | 'loss' | 'gain'; signal?: AbortSignal }
): Promise<LayerSpec[]> {
  const params = new URLSearchParams({ year: String(year) });
  if (options?.indicator) params.set('indicator', options.indicator);
  if (options?.pairYear !== undefined) params.set('pair_year', String(options.pairYear));
  if (options?.diffFilter) params.set('diff_filter', options.diffFilter);

  const res = await fetch(`${API_BASE}/layers?${params.toString()}`, { signal: options?.signal });
  const contentType = res.headers.get('content-type') || '';
  if (!res.ok || !contentType.includes('application/json')) {
    throw new Error(`Layers service unavailable (HTTP ${res.status})`);
  }
  return (await res.json()) as LayerSpec[];
}

export async function fetchFireLossStats(
  regionId: string,
  fromYear: number = 2010,
  toYear: number = 2025,
  signal?: AbortSignal
): Promise<FireLossStatsResponse> {
  try {
    const res = await fetch(`${API_BASE}/stats/fires?region_id=${regionId}&from=${fromYear}&to=${toYear}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /stats/fires error', err);
  }

  return {
    region_id: regionId,
    region_name: regionId === '15' ? 'Estado de México' : regionId,
    indicator: 'tree_cover_loss_from_fires',
    unit: 'ha',
    source: { key: 'umd_fire_loss', collection: 'v1.13' },
    canopy_threshold_pct: 30,
    scientific_disclaimer:
      'La pérdida de cobertura arbórea por incendios (UMD/GLAD v1.13, Tyukavina et al., 2022) cuantifica perturbaciones del dosel (>= 30%) cuyo agente directo fue el fuego.',
    series: [],
    data_status: 'unavailable',
  };
}

export async function fetchMunicipalFireSummary(
  fromYear: number = 2010,
  toYear: number = 2025,
  signal?: AbortSignal
): Promise<MunicipalFireSummaryResponse> {
  try {
    const res = await fetch(`${API_BASE}/stats/municipal-fires?from=${fromYear}&to=${toYear}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /stats/municipal-fires error', err);
  }

  return {
    year_from: fromYear,
    year_to: toYear,
    source: { key: 'umd_fire_loss', collection: 'v1.13' },
    municipalities_with_fire_loss: 0,
    items: [],
    data_status: 'unavailable',
  };
}

export async function fetchActiveFires(
  window: '24h' | '48h' | '7d' = '7d',
  regionId: string = '15',
  signal?: AbortSignal
): Promise<ActiveFiresResponse> {
  try {
    const res = await fetch(`${API_BASE}/fires/active?window=${window}&region_id=${regionId}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /fires/active error', err);
  }

  return {
    window,
    region_id: regionId,
    region_name: regionId === '15' ? 'Estado de México' : regionId,
    source: { key: 'nasa_firms' },
    scientific_disclaimer:
      'Una anomalía térmica satelital (NASA FIRMS) detecta radiación infrarroja activa y requiere verificación en campo.',
    state_total_hotspots: 0,
    region_hotspots_count: 0,
    high_confidence_count: 0,
    affected_municipalities_count: 0,
    max_frp_mw: 0,
    total_frp_mw: 0,
    by_sensor: {},
    by_date: [],
    by_municipality: [],
    hotspots: [],
    data_status: 'unavailable',
  };
}

export async function fetchFireWeather(
  regionId: string = '15',
  signal?: AbortSignal
): Promise<FireWeatherResponse> {
  try {
    const res = await fetch(`${API_BASE}/fires/weather?region_id=${regionId}`, { signal });
    const contentType = res.headers.get('content-type') || '';
    if (res.ok && contentType.includes('application/json')) {
      return await res.json();
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    console.warn('API /fires/weather error', err);
  }

  return {
    region_id: regionId,
    region_name: regionId === '15' ? 'Estado de México' : regionId,
    latitude: 19.35,
    longitude: -99.65,
    propensity_note: 'Telemetría meteorológica externa no disponible temporalmente.',
    source: { key: 'open_meteo' },
    data_status: 'unavailable',
  };
}
