import React, { useMemo, useState } from 'react';
import {
  Flame,
  Map as MapIcon,
  Thermometer,
  Wind,
  Droplets,
  AlertTriangle,
  ShieldAlert,
  MapPin,
  BookOpen,
  Crosshair,
  Maximize2,
  ArrowUpRight,
  RefreshCw,
  Clock,
  Satellite,
} from 'lucide-react';
import type {
  ActiveFiresResponse,
  AnnualStatsResponse,
  FireLossStatsResponse,
  FireWeatherResponse,
  LayerSpec,
  MunicipalFireSummaryItem,
  MunicipalFireSummaryResponse,
  RegionSummary,
} from '../types/forest';

export interface ForestFiresViewProps {
  selectedMunicipality: RegionSummary | null;
  municipalities: RegionSummary[];
  municipalitiesGeoJSON: GeoJSON.FeatureCollection | null;
  stateGeoJSON: GeoJSON.FeatureCollection | null;
  fireMap?: React.ReactNode;
  selectedYear: number;
  rangeFrom: number;
  rangeTo: number;
  activeWindow: '24h' | '48h' | '7d';
  onChangeRange: (fromYear: number, toYear: number) => void;
  onChangeActiveWindow: (window: '24h' | '48h' | '7d') => void;
  onSelectMunicipality: (code: string) => void;
  onSelectYear: (year: number) => void;
  onOpenYearOnMap: (year: number, indicator?: 'land_cover' | 'tree_cover_loss' | 'fire_loss') => void;
  onOpenMetadataModal: () => void;
  onRetryFireData: () => void;
  fireLossStats: FireLossStatsResponse | null;
  fireRasterLayer?: LayerSpec | null;
  municipalFireSummary: MunicipalFireSummaryResponse | null;
  activeFires: ActiveFiresResponse | null;
  fireWeather: FireWeatherResponse | null;
  annualStats: AnnualStatsResponse | null;
  isLoadingFires: boolean;
}

const ALL_YEARS = Array.from({ length: 16 }, (_, idx) => 2010 + idx);
const EDOMEX_BOUNDS: [number, number, number, number] = [-100.62, 18.36, -98.59, 20.29];
const COS_LAT = Math.cos((19.32 * Math.PI) / 180);

const MAP_WIDTH = 640;
const MAP_HEIGHT = 500;
const MAP_PAD = 22;

type PressureCategory = MunicipalFireSummaryItem['pressure_category'];
type AnnualChartMode = 'stacked' | 'fire_only' | 'share_pct';

function createProjector(bounds: [number, number, number, number]) {
  const [minLon, minLat, maxLon, maxLat] = bounds;
  const spanX = Math.max(0.01, (maxLon - minLon) * COS_LAT);
  const spanY = Math.max(0.01, maxLat - minLat);
  const innerW = MAP_WIDTH - MAP_PAD * 2;
  const innerH = MAP_HEIGHT - MAP_PAD * 2;
  const scale = Math.min(innerW / spanX, innerH / spanY);
  const offsetX = MAP_PAD + (innerW - spanX * scale) / 2;
  const offsetY = MAP_PAD + (innerH - spanY * scale) / 2;

  return (lon: number, lat: number): [number, number] => [
    offsetX + (lon - minLon) * COS_LAT * scale,
    offsetY + (maxLat - lat) * scale,
  ];
}

function ringsToSvgPath(
  rings: GeoJSON.Position[][],
  project: (lon: number, lat: number) => [number, number]
): string {
  const parts: string[] = [];
  for (const ring of rings) {
    if (!ring.length) continue;
    for (let i = 0; i < ring.length; i += 1) {
      const [lon, lat] = ring[i];
      const [x, y] = project(lon, lat);
      parts.push(`${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`);
    }
    parts.push('Z');
  }
  return parts.join(' ');
}

function geometryToSvgPath(
  geom: GeoJSON.Geometry | null | undefined,
  project: (lon: number, lat: number) => [number, number]
): string {
  if (!geom) return '';
  if (geom.type === 'Polygon') return ringsToSvgPath(geom.coordinates, project);
  if (geom.type === 'MultiPolygon') {
    return geom.coordinates.map((poly) => ringsToSvgPath(poly, project)).join(' ');
  }
  return '';
}

function getPressureMeta(cat: PressureCategory): {
  label: string;
  shortRange: string;
  fillHex: string;
  badgeClass: string;
  dotHex: string;
} {
  switch (cat) {
    case 'very_high':
      return {
        label: 'Muy alta',
        shortRange: '>= 150 ha',
        fillHex: '#9E2F12',
        badgeClass: 'bg-[#F7D7CA] text-[#85230B]',
        dotHex: '#9E2F12',
      };
    case 'high':
      return {
        label: 'Alta',
        shortRange: '50–150 ha',
        fillHex: '#E0643A',
        badgeClass: 'bg-[#FBE5DB] text-[#B8431D]',
        dotHex: '#E0643A',
      };
    case 'moderate':
      return {
        label: 'Moderada',
        shortRange: '10–50 ha',
        fillHex: '#E5A158',
        badgeClass: 'bg-[#F6E9CE] text-[#875312]',
        dotHex: '#D9862E',
      };
    case 'low':
      return {
        label: 'Baja',
        shortRange: '< 10 ha',
        fillHex: '#C5CEB8',
        badgeClass: 'bg-[#E1E8DA] text-[#355044]',
        dotHex: '#6B8B78',
      };
    case 'none':
      return {
        label: 'Sin pérdida',
        shortRange: '0 ha',
        fillHex: '#E5E0CE',
        badgeClass: 'bg-[#EAE4D3] text-[#6B8B78]',
        dotHex: '#9BA59C',
      };
    default:
      return {
        label: 'Sin dato',
        shortRange: '—',
        fillHex: '#DDD7C3',
        badgeClass: 'bg-[#EAE4D3] text-[#6B8B78]',
        dotHex: '#9BA59C',
      };
  }
}

function formatAxisHa(val: number): string {
  if (val >= 10000) return `${(val / 1000).toLocaleString('es-MX', { maximumFractionDigits: 0 })}k`;
  if (val >= 1000) return `${(val / 1000).toLocaleString('es-MX', { maximumFractionDigits: 1 })}k`;
  if (val >= 10 || val === 0) return Math.round(val).toLocaleString('es-MX');
  return val.toLocaleString('es-MX', { maximumFractionDigits: 1 });
}

function formatHa(val: number, digits = 1): string {
  return `${val.toLocaleString('es-MX', { maximumFractionDigits: digits })} ha`;
}

export const ForestFiresView: React.FC<ForestFiresViewProps> = ({
  selectedMunicipality,
  municipalities,
  municipalitiesGeoJSON,
  stateGeoJSON,
  fireMap,
  selectedYear,
  rangeFrom,
  rangeTo,
  activeWindow,
  onChangeRange,
  onChangeActiveWindow,
  onSelectMunicipality,
  onSelectYear,
  onOpenYearOnMap,
  onOpenMetadataModal,
  onRetryFireData,
  fireLossStats,
  fireRasterLayer,
  municipalFireSummary,
  activeFires,
  fireWeather,
  annualStats,
  isLoadingFires,
}) => {
  const [mapFocusMode, setMapFocusMode] = useState<'state' | 'territory'>('state');
  const [showExactFireZones, setShowExactFireZones] = useState<boolean>(true);
  const [showHotspotsOnMap, setShowHotspotsOnMap] = useState<boolean>(false);
  const [hoveredMuniCode, setHoveredMuniCode] = useState<string | null>(null);
  const [chartMode, setChartMode] = useState<AnnualChartMode>('stacked');
  const [hoveredChartYear, setHoveredChartYear] = useState<number | null>(null);
  const [pressureFilter, setPressureFilter] = useState<'all' | 'very_high' | 'high' | 'moderate'>('all');

  const safeFrom = Math.max(2010, Math.min(2024, Math.min(rangeFrom, rangeTo)));
  const safeTo = Math.max(safeFrom + 1, Math.min(2025, Math.max(rangeFrom, rangeTo)));
  const effectiveYear = Math.min(safeTo, Math.max(safeFrom, selectedYear));

  const regionCode = selectedMunicipality?.inegi_code || fireLossStats?.region_id || '15';
  const regionName = selectedMunicipality?.name || fireLossStats?.region_name || 'Estado de México';
  const isStateScope = regionCode === '15';
  const officialAreaHa = selectedMunicipality?.area_ha ?? 2235175.16;

  const sortedMunicipalities = useMemo(
    () => [...municipalities].sort((a, b) => a.name.localeCompare(b.name, 'es-MX')),
    [municipalities]
  );

  // 1. Historical UMD/GLAD v1.13 Fire Loss Series
  const isFireLossReady =
    fireLossStats?.data_status === 'ready' &&
    (fireLossStats.series || []).some((s) => s.fire_loss_ha !== null && s.fire_loss_ha !== undefined);
  const isFireLossUnavailable = fireLossStats?.data_status === 'unavailable';

  const fireSeriesPoints = useMemo(() => {
    const byYr = new Map((fireLossStats?.series || []).map((s) => [s.year, s]));
    const pts: Array<{
      year: number;
      fireHa: number | null;
      nonFireHa: number | null;
      totalGrossHa: number | null;
      sharePct: number | null;
    }> = [];

    for (let yr = safeFrom; yr <= safeTo; yr += 1) {
      const item = byYr.get(yr);
      const fireHa = item?.fire_loss_ha ?? null;
      const nonFireHa = item?.non_fire_loss_ha ?? null;
      const totalGrossHa = item?.total_gross_loss_ha ?? null;
      const sharePct =
        item?.fire_share_pct !== undefined && item?.fire_share_pct !== null
          ? item.fire_share_pct
          : fireHa !== null && totalGrossHa !== null && totalGrossHa > 0
          ? (fireHa / totalGrossHa) * 100
          : null;
      pts.push({ year: yr, fireHa, nonFireHa, totalGrossHa, sharePct });
    }
    return pts;
  }, [fireLossStats, safeFrom, safeTo]);

  const fireWindowSummary = useMemo(() => {
    const valid = fireSeriesPoints.filter((p): p is typeof p & { fireHa: number } => p.fireHa !== null);
    const totalFireHa = valid.reduce((acc, p) => acc + p.fireHa, 0);
    const totalGrossHa = valid.reduce((acc, p) => acc + (p.totalGrossHa ?? p.fireHa), 0);
    const totalNonFireHa = Math.max(0, totalGrossHa - totalFireHa);
    const avgFireHa = valid.length > 0 ? totalFireHa / valid.length : 0;
    const sharePct = totalGrossHa > 0 ? (totalFireHa / totalGrossHa) * 100 : null;
    const peak = valid.reduce<(typeof valid)[number] | null>(
      (best, cur) => (!best || cur.fireHa > best.fireHa ? cur : best),
      null
    );
    return { totalFireHa, totalGrossHa, totalNonFireHa, avgFireHa, sharePct, peak };
  }, [fireSeriesPoints]);

  // 2. Real MapBiomas Exposed Forest Cover
  const exposedForestContext = useMemo(() => {
    if (annualStats?.data_status !== 'ready') return null;
    const target =
      annualStats.series.find((s) => s.year === safeTo) ||
      annualStats.series[annualStats.series.length - 1];
    if (!target || target.total_forest_approved_ha === null || target.total_forest_approved_ha === undefined) {
      return null;
    }
    const validHa = target.valid_classified_ha ?? officialAreaHa;
    const pct = validHa > 0 ? (target.total_forest_approved_ha / validHa) * 100 : null;
    return { year: target.year, forestHa: target.total_forest_approved_ha, pct };
  }, [annualStats, safeTo, officialAreaHa]);

  // 3. Municipal Fire Pressure Lookup (125 municipalities)
  const isMunicipalSummaryReady =
    municipalFireSummary?.data_status === 'ready' && (municipalFireSummary.items?.length ?? 0) > 0;

  const municipalSummaryMap = useMemo(() => {
    const map = new Map<string, MunicipalFireSummaryItem>();
    for (const item of municipalFireSummary?.items || []) {
      map.set(item.region_id, item);
    }
    return map;
  }, [municipalFireSummary]);

  const allStateHotspots = useMemo(() => activeFires?.hotspots ?? [], [activeFires]);

  // 4. Projected SVG Territorial Map
  const mapBounds = useMemo<[number, number, number, number]>(() => {
    if (mapFocusMode === 'territory' && !isStateScope && selectedMunicipality?.bbox) {
      const [minLon, minLat, maxLon, maxLat] = selectedMunicipality.bbox;
      const padLon = Math.max(0.08, (maxLon - minLon) * 0.45);
      const padLat = Math.max(0.08, (maxLat - minLat) * 0.45);
      return [minLon - padLon, minLat - padLat, maxLon + padLon, maxLat + padLat];
    }
    return EDOMEX_BOUNDS;
  }, [mapFocusMode, isStateScope, selectedMunicipality]);

  const projector = useMemo(() => createProjector(mapBounds), [mapBounds]);

  const projectedMunicipalities = useMemo(() => {
    if (!municipalitiesGeoJSON?.features?.length) return [];
    return municipalitiesGeoJSON.features.map((feat) => {
      const code = String(feat.properties?.inegi_code || '');
      const name = String(feat.properties?.name || code);
      const summary = municipalSummaryMap.get(code);
      const cat: PressureCategory = summary?.pressure_category ?? 'nodata';
      const meta = getPressureMeta(cat);
      return {
        code,
        name,
        fireLossHa: summary?.fire_loss_ha ?? null,
        fill: meta.fillHex,
        path: geometryToSvgPath(feat.geometry, projector),
      };
    });
  }, [municipalitiesGeoJSON, municipalSummaryMap, projector]);

  const projectedStatePath = useMemo(() => {
    if (!stateGeoJSON?.features?.length) return '';
    return stateGeoJSON.features.map((f) => geometryToSvgPath(f.geometry, projector)).join(' ');
  }, [stateGeoJSON, projector]);

  const projectedHotspots = useMemo(() => {
    if (!showHotspotsOnMap) return [];
    return allStateHotspots.map((h) => {
      const [x, y] = projector(h.longitude, h.latitude);
      return { ...h, x, y };
    });
  }, [allStateHotspots, showHotspotsOnMap, projector]);

  // Exact equirectangular image frame aligned 1:1 with createProjector(mapBounds)
  const fireOverlayFrame = useMemo(() => {
    const [bMinLon, bMinLat, bMaxLon, bMaxLat] = mapBounds;
    const [x0, y0] = projector(bMinLon, bMaxLat);
    const [x1, y1] = projector(bMaxLon, bMinLat);
    const query = new URLSearchParams({
      from: String(safeFrom),
      to: String(safeTo),
      min_lon: bMinLon.toFixed(5),
      min_lat: bMinLat.toFixed(5),
      max_lon: bMaxLon.toFixed(5),
      max_lat: bMaxLat.toFixed(5),
      w: '960',
      h: '780',
    });
    return {
      x: x0,
      y: y0,
      width: Math.max(1, x1 - x0),
      height: Math.max(1, y1 - y0),
      href: `/api/v1/forest/fires/overlay.png?${query.toString()}`,
    };
  }, [mapBounds, projector, safeFrom, safeTo]);

  const hoveredMuniSummary = hoveredMuniCode ? municipalSummaryMap.get(hoveredMuniCode) || null : null;

  // 5. Annual Fire vs Non-Fire SVG Chart Geometry
  const annualChart = useMemo(() => {
    const width = 760;
    const height = 264;
    const padLeft = 58;
    const padRight = 18;
    const padTop = 22;
    const padBottom = 36;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const vals = fireSeriesPoints.map((p) => {
      if (chartMode === 'share_pct') return p.sharePct ?? 0;
      if (chartMode === 'fire_only') return p.fireHa ?? 0;
      return (p.fireHa ?? 0) + (p.nonFireHa ?? 0);
    });
    const rawMax = Math.max(1, ...vals);
    const maxVal = chartMode === 'share_pct' ? 100 : rawMax * 1.15;
    const slotW = fireSeriesPoints.length > 0 ? plotW / fireSeriesPoints.length : plotW;
    const barW = Math.min(34, Math.max(10, slotW * 0.62));

    return { width, height, padLeft, padRight, padTop, padBottom, plotW, plotH, maxVal, slotW, barW };
  }, [fireSeriesPoints, chartMode]);

  const activeChartPoint = useMemo(() => {
    const targetYr = hoveredChartYear ?? effectiveYear;
    return (
      fireSeriesPoints.find((p) => p.year === targetYr) ||
      fireSeriesPoints[fireSeriesPoints.length - 1] ||
      null
    );
  }, [fireSeriesPoints, hoveredChartYear, effectiveYear]);

  // 6. Priority Municipalities Ranking Table
  const rankedMunicipalities = useMemo(() => {
    const items = (municipalFireSummary?.items || []).filter(
      (i) => i.fire_loss_ha !== null && i.fire_loss_ha !== undefined
    );
    const filtered =
      pressureFilter === 'all' ? items : items.filter((i) => i.pressure_category === pressureFilter);
    return [...filtered]
      .sort((a, b) => (b.fire_loss_ha ?? 0) - (a.fire_loss_ha ?? 0))
      .slice(0, 12);
  }, [municipalFireSummary, pressureFilter]);

  const pressureTierCounts = useMemo(() => {
    const counts = { very_high: 0, high: 0, moderate: 0, low: 0, none: 0 };
    for (const item of municipalFireSummary?.items || []) {
      if (item.pressure_category in counts) {
        counts[item.pressure_category as keyof typeof counts] += 1;
      }
    }
    return counts;
  }, [municipalFireSummary]);

  const isFirmsReady = activeFires?.data_status === 'ready';
  const isWeatherReady = fireWeather?.data_status === 'ready';
  const leadHotspot = useMemo(() => {
    const scoped = isStateScope
      ? allStateHotspots
      : allStateHotspots.filter((h) => h.region_id === regionCode);
    return scoped[0] || allStateHotspots[0] || null;
  }, [allStateHotspots, isStateScope, regionCode]);

  return (
    <div
      className="flex-1 overflow-y-auto overflow-x-hidden bg-[#F4F1EA] text-[#1B2A24] font-['Plus_Jakarta_Sans',sans-serif]"
      aria-label="Vista de monitoreo satelital de incendios forestales"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-10">
        {/* 1. Editorial Header & Sculpted Controls Well (Focused on Fire-Driven Tree Cover Loss) */}
        <section className="space-y-6">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-5">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-xs text-[#6B8B78]">
                <span className="inline-flex items-center gap-1.5 font-semibold text-[#9E2F12]">
                  <Flame className="w-3.5 h-3.5 text-[#E0643A]" />
                  <span>Monitoreo satelital de incendios forestales</span>
                </span>
                <span>·</span>
                <span>Pérdida arbórea por fuego (UMD/GLAD v1.13 · 30 m)</span>
              </div>
              <h1 className="font-['Outfit',sans-serif] text-2xl sm:text-3xl lg:text-4xl font-light tracking-tight text-[#1B2A24] flex flex-wrap items-baseline gap-2.5">
                <span>{regionName}</span>
                <span className="text-xs sm:text-sm font-medium text-[#355044] bg-[#D9D1B8] px-2.5 py-0.5 rounded-full tabular-nums">
                  Clave {regionCode}
                </span>
              </h1>
              <p className="text-xs sm:text-sm text-[#6B8B78] tabular-nums">
                Superficie oficial INEGI (dic-2023):{' '}
                <strong className="text-[#1B2A24] font-semibold">
                  {officialAreaHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
                </strong>
                {' · '}
                Periodo analizado: <strong className="text-[#1B2A24] font-semibold">{safeFrom}–{safeTo}</strong>
                {' · '}
                Umbral de dosel &ge; 30%
              </p>
            </div>

            {/* Single Recessed Clay Well for Territory, Period & Map Return */}
            <div className="rounded-3xl bg-[#EAE4D3] p-3 sm:p-3.5 shadow-[inset_4px_4px_10px_rgba(107,139,120,0.18),inset_-4px_-4px_10px_rgba(255,255,255,0.85)] flex flex-wrap items-center gap-2.5">
              <label className="flex items-center gap-1.5 text-xs text-[#6B8B78]">
                <span className="sr-only">Seleccionar territorio</span>
                <select
                  aria-label="Territorio analizado en incendios"
                  value={regionCode}
                  onChange={(e) => onSelectMunicipality(e.target.value)}
                  className="rounded-full bg-[#F4F1EA] border border-[#6B8B78]/25 px-3 py-1.5 text-xs font-semibold text-[#1B2A24] focus:outline-none focus:ring-2 focus:ring-[#355044]/40 max-w-[215px]"
                >
                  <option value="15">Estado de México (Total)</option>
                  {sortedMunicipalities.map((m) => (
                    <option key={m.inegi_code} value={m.inegi_code}>
                      {m.name} ({m.inegi_code})
                    </option>
                  ))}
                </select>
              </label>

              <div className="flex items-center gap-1.5 text-xs">
                <select
                  aria-label="Año inicial de serie de incendios"
                  value={safeFrom}
                  onChange={(e) => {
                    const nextFrom = Number(e.target.value);
                    const nextTo = nextFrom >= safeTo ? Math.min(2025, nextFrom + 1) : safeTo;
                    onChangeRange(nextFrom, nextTo);
                  }}
                  className="rounded-full bg-[#F4F1EA] border border-[#6B8B78]/25 px-2.5 py-1.5 text-xs font-semibold text-[#1B2A24] tabular-nums focus:outline-none focus:ring-2 focus:ring-[#355044]/40"
                >
                  {ALL_YEARS.filter((y) => y < 2025).map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
                <span className="text-[#6B8B78] font-medium">a</span>
                <select
                  aria-label="Año final de serie de incendios"
                  value={safeTo}
                  onChange={(e) => {
                    const nextTo = Number(e.target.value);
                    const nextFrom = nextTo <= safeFrom ? Math.max(2010, nextTo - 1) : safeFrom;
                    onChangeRange(nextFrom, nextTo);
                  }}
                  className="rounded-full bg-[#F4F1EA] border border-[#6B8B78]/25 px-2.5 py-1.5 text-xs font-semibold text-[#1B2A24] tabular-nums focus:outline-none focus:ring-2 focus:ring-[#355044]/40"
                >
                  {ALL_YEARS.filter((y) => y > safeFrom).map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
                {(safeFrom !== 2010 || safeTo !== 2025) && (
                  <button
                    type="button"
                    onClick={() => onChangeRange(2010, 2025)}
                    className="px-2.5 py-1.5 rounded-full bg-[#D9D1B8] hover:bg-[#B9C8B2] text-[11px] font-semibold text-[#1B2A24] transition-colors"
                  >
                    2010–2025
                  </button>
                )}
              </div>

              <button
                type="button"
                onClick={() => onOpenYearOnMap(effectiveYear, 'fire_loss')}
                className="inline-flex items-center gap-1.5 rounded-full bg-[#355044] hover:bg-[#1B2A24] text-[#F4F1EA] px-3.5 py-1.5 text-xs font-semibold transition-colors shadow-xs"
              >
                <MapIcon className="w-3.5 h-3.5 text-[#A3C962]" />
                <span>Ver zonas en mapa ({effectiveYear})</span>
              </button>
            </div>
          </div>

          {/* Open-Air Editorial Verdict Strip (100% Focused on Fire-Driven Tree Cover Loss) */}
          {isLoadingFires && !isFireLossReady ? (
            <div className="border-y border-[#6B8B78]/20 py-5 flex items-center gap-3 text-xs text-[#6B8B78] animate-pulse">
              <div className="w-8 h-8 rounded-xl bg-[#D9D1B8]" />
              <div className="space-y-1.5 flex-1">
                <div className="h-3.5 w-64 rounded bg-[#D9D1B8]" />
                <div className="h-3 w-80 rounded bg-[#D9D1B8]/70" />
              </div>
            </div>
          ) : isFireLossUnavailable ? (
            <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/35 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-[#E0643A] shrink-0 mt-0.5" />
                <div className="space-y-0.5">
                  <h2 className="font-semibold text-[#1B2A24]">
                    Servicio histórico de incendios forestales (UMD/GLAD v1.13) no disponible temporalmente
                  </h2>
                  <p className="text-[#6B8B78]">
                    No fue posible consultar la serie de pérdida arbórea por fuego para {regionName} ({regionCode}). La falta de respuesta no equivale a cero afectación.
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={onRetryFireData}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#E0643A] hover:bg-[#c9532b] text-white font-semibold shrink-0"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Reintentar consulta</span>
              </button>
            </div>
          ) : !isFireLossReady ? (
            <div className="rounded-2xl bg-[#EAE4D3] border border-[#6B8B78]/20 p-4 flex items-center gap-3 text-xs">
              <Clock className="w-5 h-5 text-[#E0643A] shrink-0" />
              <div>
                <h2 className="font-semibold text-[#1B2A24]">Serie UMD/GLAD en cola de ingesta</h2>
                <p className="text-[#6B8B78]">
                  Aún no hay registros de pérdida arbórea por incendios cargados para {regionName} ({regionCode}).
                </p>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 border-y border-[#6B8B78]/20 py-5 lg:divide-x lg:divide-[#6B8B78]/20">
              {/* Verdict 1: Accumulated Fire-Driven Tree Cover Loss */}
              <div className="space-y-1">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Pérdida arbórea por incendios ({safeFrom}–{safeTo})
                </span>
                <div className="flex items-baseline gap-2 flex-wrap tabular-nums">
                  <span className="font-['Outfit',sans-serif] text-3xl sm:text-4xl font-light tracking-tight text-[#9E2F12]">
                    {formatHa(fireWindowSummary.totalFireHa, 1)}
                  </span>
                  {fireWindowSummary.sharePct !== null && (
                    <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-[#F7D7CA] text-[#85230B]">
                      {fireWindowSummary.sharePct.toFixed(1)}% por fuego
                    </span>
                  )}
                </div>
                <span className="text-[11px] text-[#6B8B78] block tabular-nums">
                  Promedio anual: <strong className="text-[#1B2A24]">{formatHa(fireWindowSummary.avgFireHa, 1)}/año</strong> · UMD/GLAD 30 m
                </span>
              </div>

              {/* Verdict 2: Peak Fire Year */}
              <div className="space-y-1 lg:pl-6">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Año de mayor afectación por incendios
                </span>
                {fireWindowSummary.peak && fireWindowSummary.peak.fireHa > 0 ? (
                  <>
                    <div className="flex items-baseline gap-2.5 flex-wrap tabular-nums">
                      <button
                        type="button"
                        onClick={() => onSelectYear(fireWindowSummary.peak!.year)}
                        className="font-['Outfit',sans-serif] text-3xl sm:text-4xl font-light tracking-tight text-[#1B2A24] hover:text-[#9E2F12] transition-colors"
                      >
                        {fireWindowSummary.peak.year}
                      </button>
                      <span className="text-sm font-semibold text-[#9E2F12]">
                        {formatHa(fireWindowSummary.peak.fireHa, 1)}
                      </span>
                    </div>
                    <span className="text-[11px] text-[#6B8B78] block tabular-nums">
                      {fireWindowSummary.peak.sharePct !== null
                        ? `${fireWindowSummary.peak.sharePct.toFixed(1)}% de la pérdida de dosel de ese año`
                        : 'Pico máximo del periodo analizado'}
                    </span>
                  </>
                ) : (
                  <span className="text-sm text-[#6B8B78] block pt-1">Sin eventos de dosel registrados</span>
                )}
              </div>

              {/* Verdict 3: Non-Fire Canopy Loss Contrast */}
              <div className="space-y-1.5 lg:pl-6">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Incendios frente a otros agentes ({safeFrom}–{safeTo})
                </span>
                <div className="flex items-baseline gap-2 flex-wrap tabular-nums">
                  <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#355044]">
                    {formatHa(fireWindowSummary.totalNonFireHa, 1)}
                  </span>
                  <span className="text-xs text-[#6B8B78]">otros factores</span>
                </div>
                {fireWindowSummary.totalGrossHa > 0 && (
                  <div className="h-2 w-full rounded-full overflow-hidden bg-[#D9D1B8] flex">
                    <div
                      className="h-full bg-[#C8431C]"
                      style={{
                        width: `${(fireWindowSummary.totalFireHa / fireWindowSummary.totalGrossHa) * 100}%`,
                      }}
                      title={`Incendios: ${formatHa(fireWindowSummary.totalFireHa, 1)}`}
                    />
                    <div
                      className="h-full bg-[#8FA696]"
                      style={{
                        width: `${(fireWindowSummary.totalNonFireHa / fireWindowSummary.totalGrossHa) * 100}%`,
                      }}
                      title={`Otros agentes sin fuego: ${formatHa(fireWindowSummary.totalNonFireHa, 1)}`}
                    />
                  </div>
                )}
                <span className="text-[11px] text-[#6B8B78] block tabular-nums">
                  Pérdida bruta total Hansen: {formatHa(fireWindowSummary.totalGrossHa, 1)}
                </span>
              </div>

              {/* Verdict 4: Exposed Approved Forest Cover (MapBiomas) */}
              <div className="space-y-1 lg:pl-6">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Dosel forestal expuesto ({exposedForestContext?.year || safeTo})
                </span>
                {exposedForestContext ? (
                  <>
                    <div className="flex items-baseline gap-2 flex-wrap tabular-nums">
                      <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#355044]">
                        {formatHa(exposedForestContext.forestHa, 0)}
                      </span>
                      {exposedForestContext.pct !== null && (
                        <span className="text-xs font-semibold text-[#355044] bg-[#D9D1B8] px-2 py-0.5 rounded-full">
                          {exposedForestContext.pct.toFixed(1)}%
                        </span>
                      )}
                    </div>
                    <span className="text-[11px] text-[#6B8B78] block">
                      Cobertura Forestal Aprobada (MapBiomas Col. 1.0)
                    </span>
                  </>
                ) : (
                  <span className="text-xs text-[#6B8B78] block pt-1">
                    {isMunicipalSummaryReady
                      ? `${municipalFireSummary?.municipalities_with_fire_loss || 0} de 125 municipios con afectación por fuego`
                      : 'Consultando cobertura forestal MapBiomas...'}
                  </span>
                )}
              </div>
            </div>
          )}
        </section>

        {/* 2. PROTAGONIST CHART: Annual Fire-Driven vs Non-Fire Tree Cover Loss (2010–2025) */}
        {isFireLossReady && (
          <section className="space-y-4">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
              <div className="space-y-1">
                <div className="h-1 w-8 rounded-full bg-[#9E2F12]" />
                <h2 className="font-['Outfit',sans-serif] text-lg sm:text-xl font-medium text-[#1B2A24]">
                  Pérdida anual de cobertura arbórea por incendios ({safeFrom}–{safeTo})
                </h2>
                <p className="text-xs text-[#6B8B78]">
                  Hectáreas de dosel (&ge; 30%) perdidas directamente por incendios forestales en {regionName}, contrastadas con otros factores de pérdida (UMD/GLAD v1.13, Tyukavina et al., 2022).
                </p>
              </div>

              <div
                role="group"
                aria-label="Modo de visualización de la serie anual de incendios"
                className="inline-flex items-center gap-0.5 bg-[#D9D1B8] p-0.5 rounded-full text-[11px] font-semibold shrink-0"
              >
                {(
                  [
                    { key: 'stacked', label: 'Incendios vs. otros' },
                    { key: 'fire_only', label: 'Solo incendios (ha)' },
                    { key: 'share_pct', label: '% por fuego' },
                  ] as const
                ).map((m) => (
                  <button
                    key={m.key}
                    type="button"
                    onClick={() => setChartMode(m.key)}
                    className={`px-3 py-1 rounded-full transition-colors ${
                      chartMode === m.key
                        ? 'bg-[#355044] text-[#F4F1EA]'
                        : 'text-[#355044] hover:text-[#1B2A24]'
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-3xl bg-[#EAE4D3]/75 border border-[#6B8B78]/20 p-4 sm:p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="inline-flex items-center gap-1.5 text-[#1B2A24] font-medium">
                    <span className="w-3 h-3 rounded-sm bg-[#C8431C]" />
                    <span>Pérdida directa por incendios (ha)</span>
                  </span>
                  {chartMode === 'stacked' && (
                    <span className="inline-flex items-center gap-1.5 text-[#1B2A24] font-medium">
                      <span className="w-3 h-3 rounded-sm bg-[#9CB2A2]" />
                      <span>Otros agentes sin fuego (ha)</span>
                    </span>
                  )}
                  {chartMode === 'fire_only' && (
                    <span className="inline-flex items-center gap-1.5 text-[#6B8B78]">
                      <span className="w-4 h-0.5 bg-[#355044]" />
                      <span>Media del periodo ({formatHa(fireWindowSummary.avgFireHa, 1)}/año)</span>
                    </span>
                  )}
                </div>

                {activeChartPoint && (
                  <div className="flex flex-wrap items-center gap-2 text-xs tabular-nums">
                    <span className="font-semibold text-[#1B2A24]">
                      Año {activeChartPoint.year}:{' '}
                      <span className="text-[#9E2F12]">
                        {activeChartPoint.fireHa !== null ? formatHa(activeChartPoint.fireHa, 2) : '—'}
                      </span>{' '}
                      por fuego
                      {activeChartPoint.totalGrossHa !== null && (
                        <span className="text-[#6B8B78] font-normal">
                          {' '}
                          de {formatHa(activeChartPoint.totalGrossHa, 2)} totales (
                          {(activeChartPoint.sharePct ?? 0).toFixed(1)}%)
                        </span>
                      )}
                    </span>
                    <button
                      type="button"
                      onClick={() => onOpenYearOnMap(activeChartPoint.year, 'fire_loss')}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#355044] hover:text-[#E0643A]"
                    >
                      <span>Ver zonas {activeChartPoint.year} en mapa</span>
                      <ArrowUpRight className="w-3 h-3" />
                    </button>
                  </div>
                )}
              </div>

              <div className="w-full overflow-x-auto pb-1">
                <svg
                  viewBox={`0 0 ${annualChart.width} ${annualChart.height}`}
                  className="w-full min-w-[540px] h-auto select-none"
                  role="img"
                  aria-label={`Serie anual de pérdida arbórea por incendios forestales de ${safeFrom} a ${safeTo} en ${regionName}`}
                >
                  {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
                    const y = annualChart.padTop + annualChart.plotH * (1 - ratio);
                    const val = annualChart.maxVal * ratio;
                    return (
                      <g key={ratio}>
                        <line
                          x1={annualChart.padLeft}
                          y1={y}
                          x2={annualChart.width - annualChart.padRight}
                          y2={y}
                          stroke={ratio === 0 ? '#1B2A24' : '#6B8B78'}
                          strokeOpacity={ratio === 0 ? 0.45 : 0.18}
                          strokeDasharray={ratio === 0 ? undefined : '3 3'}
                        />
                        <text
                          x={annualChart.padLeft - 8}
                          y={y + 4}
                          textAnchor="end"
                          className="text-[10.5px] fill-[#6B8B78] tabular-nums"
                        >
                          {chartMode === 'share_pct' ? `${Math.round(val)}%` : formatAxisHa(val)}
                        </text>
                      </g>
                    );
                  })}

                  {chartMode === 'fire_only' && fireWindowSummary.avgFireHa > 0 && (
                    <line
                      x1={annualChart.padLeft}
                      y1={
                        annualChart.padTop +
                        annualChart.plotH -
                        (fireWindowSummary.avgFireHa / annualChart.maxVal) * annualChart.plotH
                      }
                      x2={annualChart.width - annualChart.padRight}
                      y2={
                        annualChart.padTop +
                        annualChart.plotH -
                        (fireWindowSummary.avgFireHa / annualChart.maxVal) * annualChart.plotH
                      }
                      stroke="#355044"
                      strokeWidth={1.3}
                      strokeDasharray="4 3"
                    />
                  )}

                  {fireSeriesPoints.map((pt, idx) => {
                    const slotX = annualChart.padLeft + idx * annualChart.slotW;
                    const barX = slotX + (annualChart.slotW - annualChart.barW) / 2;
                    const baseBottom = annualChart.padTop + annualChart.plotH;
                    const isSelected = pt.year === effectiveYear;
                    const isHovered = pt.year === hoveredChartYear;
                    const isPeak = fireWindowSummary.peak?.year === pt.year;

                    const fireVal = pt.fireHa ?? 0;
                    const otherVal = pt.nonFireHa ?? 0;
                    const shareVal = pt.sharePct ?? 0;

                    let fireH = 0;
                    let otherH = 0;
                    if (chartMode === 'share_pct') {
                      fireH = shareVal > 0 ? Math.max(2, (shareVal / 100) * annualChart.plotH) : 0;
                    } else if (chartMode === 'fire_only') {
                      fireH = fireVal > 0 ? Math.max(2, (fireVal / annualChart.maxVal) * annualChart.plotH) : 0;
                    } else {
                      fireH = fireVal > 0 ? Math.max(2, (fireVal / annualChart.maxVal) * annualChart.plotH) : 0;
                      otherH = otherVal > 0 ? Math.max(1.5, (otherVal / annualChart.maxVal) * annualChart.plotH) : 0;
                    }

                    const fireY = baseBottom - fireH;
                    const otherY = fireY - otherH;

                    return (
                      <g
                        key={pt.year}
                        className="cursor-pointer focus:outline-none"
                        tabIndex={0}
                        role="button"
                        aria-label={`Año ${pt.year}: ${fireVal.toFixed(1)} hectáreas por incendios (${shareVal.toFixed(
                          1
                        )}% del total)`}
                        onClick={() => onSelectYear(pt.year)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onSelectYear(pt.year);
                          }
                        }}
                        onMouseEnter={() => setHoveredChartYear(pt.year)}
                        onMouseLeave={() => setHoveredChartYear(null)}
                        onFocus={() => setHoveredChartYear(pt.year)}
                        onBlur={() => setHoveredChartYear(null)}
                      >
                        <rect
                          x={slotX + 2}
                          y={annualChart.padTop}
                          width={Math.max(8, annualChart.slotW - 4)}
                          height={annualChart.plotH}
                          rx={5}
                          fill="#D9D1B8"
                          fillOpacity={isSelected ? 0.55 : isHovered ? 0.35 : 0}
                        />

                        {chartMode === 'stacked' && otherH > 0 && (
                          <rect
                            x={barX}
                            y={otherY}
                            width={annualChart.barW}
                            height={otherH}
                            rx={2.5}
                            fill="#9CB2A2"
                          />
                        )}

                        {fireH > 0 && (
                          <rect
                            x={barX}
                            y={fireY}
                            width={annualChart.barW}
                            height={fireH}
                            rx={chartMode === 'stacked' && otherH > 0 ? 1.5 : 3.5}
                            fill={isSelected ? '#85230B' : isPeak ? '#9E2F12' : '#C8431C'}
                          />
                        )}

                        {(isSelected || isPeak || isHovered) && (fireH > 0 || otherH > 0) && (
                          <text
                            x={slotX + annualChart.slotW / 2}
                            y={(chartMode === 'stacked' && otherH > 0 ? otherY : fireY) - 5}
                            textAnchor="middle"
                            className="text-[10px] font-semibold fill-[#85230B] tabular-nums"
                          >
                            {chartMode === 'share_pct'
                              ? `${Math.round(shareVal)}%`
                              : formatAxisHa(fireVal)}
                          </text>
                        )}

                        <text
                          x={slotX + annualChart.slotW / 2}
                          y={annualChart.height - 10}
                          textAnchor="middle"
                          className={`text-[10.5px] tabular-nums ${
                            isSelected ? 'fill-[#1B2A24] font-bold' : 'fill-[#6B8B78]'
                          }`}
                        >
                          {pt.year}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>

              <div className="rounded-2xl bg-[#F4F1EA] border border-[#6B8B78]/20 px-3.5 py-2.5 text-[11px] text-[#6B8B78] leading-relaxed">
                <strong className="text-[#1B2A24]">Alcance científico UMD/GLAD v1.13:</strong>{' '}
                {fireLossStats?.scientific_disclaimer}
              </div>
            </div>
          </section>
        )}

        {/* 3. Spatial Distribution (125 Municipalities Choropleth + Priority Ranking) */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Left (6 cols): Territorial Fire-Loss Choropleth */}
          <div className="lg:col-span-6 space-y-3.5">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div className="space-y-1">
                <div className="h-1 w-8 rounded-full bg-[#E0643A]" />
                <h2 className="font-['Outfit',sans-serif] text-lg font-medium text-[#1B2A24]">
                  Distribución municipal de pérdida por incendios ({safeFrom}–{safeTo})
                </h2>
                <p className="text-xs text-[#6B8B78]">
                  Haz clic en cualquier municipio para consultar su serie histórica de pérdida arbórea por fuego.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setShowExactFireZones((prev) => !prev)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition-colors ${
                    showExactFireZones
                      ? 'bg-[#9E2F12] text-white'
                      : 'bg-[#D9D1B8] text-[#355044] hover:bg-[#B9C8B2]'
                  }`}
                >
                  {showExactFireZones ? 'Zonas exactas (30 m)' : 'Solo coropleta'}
                </button>
                {!isStateScope && (
                  <button
                    type="button"
                    onClick={() => setMapFocusMode((prev) => (prev === 'state' ? 'territory' : 'state'))}
                    className="px-2.5 py-1 rounded-full bg-[#D9D1B8] hover:bg-[#B9C8B2] text-[11px] font-semibold text-[#1B2A24]"
                  >
                    {mapFocusMode === 'territory' ? 'Ver todo el estado' : 'Enfocar municipio'}
                  </button>
                )}
                {!isStateScope && (
                  <button
                    type="button"
                    onClick={() => {
                      onSelectMunicipality('15');
                      setMapFocusMode('state');
                    }}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#355044] text-[11px] font-semibold text-[#F4F1EA]"
                  >
                    <Maximize2 className="w-3 h-3 text-[#A3C962]" />
                    <span>Estado (15)</span>
                  </button>
                )}
              </div>
            </div>

            <div className="rounded-3xl bg-[#EAE4D3]/80 border border-[#6B8B78]/20 p-3.5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs min-h-[24px]">
                <div className="flex items-center gap-2 text-[#1B2A24] min-w-0">
                  <Crosshair className="w-3.5 h-3.5 text-[#E0643A] shrink-0" />
                  {hoveredMuniSummary ? (
                    <span className="truncate tabular-nums">
                      <strong>{hoveredMuniSummary.name}</strong> ({hoveredMuniSummary.region_id}):{' '}
                      <strong className="text-[#9E2F12]">
                        {formatHa(hoveredMuniSummary.fire_loss_ha ?? 0, 1)}
                      </strong>
                      {hoveredMuniSummary.fire_share_pct !== null &&
                        hoveredMuniSummary.fire_share_pct !== undefined && (
                          <> ({hoveredMuniSummary.fire_share_pct.toFixed(0)}% del total)</>
                        )}
                    </span>
                  ) : (
                    <span className="text-[#6B8B78] truncate">
                      {isMunicipalSummaryReady
                        ? `${municipalFireSummary?.municipalities_with_fire_loss || 0} de 125 municipios registran pérdida arbórea por incendios.`
                        : 'Pasa el cursor sobre un municipio para ver su afectación.'}
                    </span>
                  )}
                </div>

                {isFirmsReady && allStateHotspots.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setShowHotspotsOnMap((prev) => !prev)}
                    className={`px-2.5 py-0.5 rounded-full text-[10.5px] font-semibold transition-colors shrink-0 ${
                      showHotspotsOnMap
                        ? 'bg-[#9E2F12] text-white'
                        : 'bg-[#D9D1B8] text-[#355044] hover:text-[#1B2A24]'
                    }`}
                  >
                    {showHotspotsOnMap ? 'Ocultar focos FIRMS' : `Superponer focos FIRMS (${allStateHotspots.length})`}
                  </button>
                )}
              </div>

              <div className="relative rounded-2xl bg-[#F4F1EA] border border-[#6B8B78]/15 overflow-hidden">
                {projectedMunicipalities.length > 0 ? (
                  <svg
                    viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
                    className="w-full h-auto max-h-[410px] block select-none"
                    role="img"
                    aria-label="Mapa municipal del Estado de México coloreado por pérdida arbórea por incendios UMD v1.13"
                  >
                    <g>
                      {projectedMunicipalities.map((m) => {
                        const isSelected = !isStateScope && m.code === regionCode;
                        const isHovered = m.code === hoveredMuniCode;
                        const baseFill = showExactFireZones
                          ? isSelected
                            ? '#DFD6BE'
                            : '#ECE6D6'
                          : m.fill;
                        const baseOpacity = showExactFireZones
                          ? isSelected
                            ? 0.95
                            : isHovered
                            ? 0.9
                            : 0.72
                          : isSelected
                          ? 0.96
                          : isHovered
                          ? 0.88
                          : isStateScope
                          ? 0.82
                          : 0.42;
                        const borderColor = showExactFireZones
                          ? isSelected || isHovered
                            ? '#1B2A24'
                            : '#6B8B78'
                          : isSelected || isHovered
                          ? '#1B2A24'
                          : '#F4F1EA';
                        return (
                          <path
                            key={m.code}
                            d={m.path}
                            fill={baseFill}
                            fillOpacity={baseOpacity}
                            stroke={borderColor}
                            strokeWidth={isSelected ? 1.9 : isHovered ? 1.2 : showExactFireZones ? 0.55 : 0.65}
                            className="cursor-pointer transition-opacity duration-150 focus:outline-none"
                            tabIndex={0}
                            role="button"
                            aria-label={`${m.name} (${m.code}): ${
                              m.fireLossHa !== null ? `${m.fireLossHa} ha de pérdida por fuego` : 'sin dato'
                            }`}
                            onMouseEnter={() => setHoveredMuniCode(m.code)}
                            onMouseLeave={() => setHoveredMuniCode((prev) => (prev === m.code ? null : prev))}
                            onFocus={() => setHoveredMuniCode(m.code)}
                            onBlur={() => setHoveredMuniCode((prev) => (prev === m.code ? null : prev))}
                            onClick={() => onSelectMunicipality(m.code)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter' || e.key === ' ') {
                                e.preventDefault();
                                onSelectMunicipality(m.code);
                              }
                            }}
                          />
                        );
                      })}
                    </g>

                    {showExactFireZones && (
                      <image
                        href={fireOverlayFrame.href}
                        x={fireOverlayFrame.x}
                        y={fireOverlayFrame.y}
                        width={fireOverlayFrame.width}
                        height={fireOverlayFrame.height}
                        preserveAspectRatio="none"
                        pointerEvents="none"
                      />
                    )}

                    {projectedStatePath && (
                      <path
                        d={projectedStatePath}
                        fill="none"
                        stroke="#355044"
                        strokeWidth={1.4}
                        strokeOpacity={0.75}
                        pointerEvents="none"
                      />
                    )}

                    {showHotspotsOnMap && (
                      <g pointerEvents="none">
                        {projectedHotspots.map((h) => (
                          <circle
                            key={h.id}
                            cx={h.x}
                            cy={h.y}
                            r={4}
                            fill="#9E2F12"
                            stroke="#FEF08A"
                            strokeWidth={1.2}
                          />
                        ))}
                      </g>
                    )}
                  </svg>
                ) : (
                  <div className="h-60 flex flex-col items-center justify-center p-6 text-center space-y-2 text-xs text-[#6B8B78]">
                    <MapPin className="w-6 h-6 text-[#E0643A]" />
                    <p className="font-semibold text-[#1B2A24]">Cartografía municipal INEGI en carga</p>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5 text-[11px]">
                {showExactFireZones ? (
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-semibold text-[#355044]">Zonas quemadas (30 m):</span>
                    {[
                      { label: '2010–2014', color: '#f59e0b' },
                      { label: '2015–2019', color: '#ea580c' },
                      { label: '2020–2025', color: '#dc2626' },
                    ].map((ep) => (
                      <span key={ep.label} className="inline-flex items-center gap-1 text-[#1B2A24]">
                        <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: ep.color }} />
                        <span>{ep.label}</span>
                      </span>
                    ))}
                  </div>
                ) : (
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-semibold text-[#355044]">Pérdida acumulada:</span>
                    {(['very_high', 'high', 'moderate', 'low', 'none'] as const).map((cat) => {
                      const m = getPressureMeta(cat);
                      return (
                        <span key={cat} className="inline-flex items-center gap-1 text-[#1B2A24]">
                          <span
                            className="w-2.5 h-2.5 rounded-sm border border-[#1B2A24]/15"
                            style={{ backgroundColor: m.fillHex }}
                          />
                          <span>{m.shortRange}</span>
                        </span>
                      );
                    })}
                  </div>
                )}

                <button
                  type="button"
                  onClick={() => onOpenYearOnMap(safeTo, 'fire_loss')}
                  className="inline-flex items-center gap-1 font-semibold text-[#355044] hover:text-[#9E2F12] transition-colors"
                >
                  <span>Explorar con satélite</span>
                  <ArrowUpRight className="w-3 h-3" />
                </button>
              </div>
            </div>
          </div>

          {/* Right (6 cols): Top Municipalities by Fire-Driven Canopy Loss */}
          <div className="lg:col-span-6 space-y-3.5">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div className="space-y-1">
                <div className="h-1 w-8 rounded-full bg-[#355044]" />
                <h2 className="font-['Outfit',sans-serif] text-lg font-medium text-[#1B2A24]">
                  Municipios con mayor pérdida por incendios ({safeFrom}–{safeTo})
                </h2>
                <p className="text-xs text-[#6B8B78] tabular-nums">
                  {pressureTierCounts.very_high} muy alta (&ge; 150 ha) · {pressureTierCounts.high} alta (50–150 ha) ·{' '}
                  {pressureTierCounts.moderate} moderada (10–50 ha).
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Filtrar ranking municipal">
                {(
                  [
                    { key: 'all', label: 'Todos' },
                    { key: 'very_high', label: '>= 150 ha' },
                    { key: 'high', label: '50–150 ha' },
                    { key: 'moderate', label: '10–50 ha' },
                  ] as const
                ).map((f) => (
                  <button
                    key={f.key}
                    type="button"
                    onClick={() => setPressureFilter(f.key)}
                    className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition-colors ${
                      pressureFilter === f.key
                        ? 'bg-[#355044] text-[#F4F1EA]'
                        : 'bg-[#D9D1B8]/70 text-[#355044] hover:bg-[#D9D1B8]'
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            {isMunicipalSummaryReady && rankedMunicipalities.length > 0 ? (
              <div className="overflow-x-auto border-y border-[#6B8B78]/20">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-[#6B8B78]/20 text-[11px] text-[#6B8B78]">
                      <th className="py-2.5 pr-3 font-semibold">Municipio</th>
                      <th className="py-2.5 px-2.5 font-semibold text-right">Pérdida fuego</th>
                      <th className="py-2.5 px-2.5 font-semibold hidden sm:table-cell">% por fuego</th>
                      <th className="py-2.5 pl-2.5 font-semibold text-right">Año pico</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#6B8B78]/15">
                    {rankedMunicipalities.map((row) => {
                      const isCurrent = row.region_id === regionCode;
                      const share = row.fire_share_pct ?? 0;
                      return (
                        <tr
                          key={row.region_id}
                          className={`transition-colors ${isCurrent ? 'bg-[#EAE4D3]' : 'hover:bg-[#EAE4D3]/55'}`}
                        >
                          <td className="py-2.5 pr-3">
                            <button
                              type="button"
                              onClick={() => onSelectMunicipality(row.region_id)}
                              className="text-left font-semibold text-[#1B2A24] hover:text-[#E0643A] transition-colors flex items-center gap-1.5"
                            >
                              <span>{row.name}</span>
                              <span className="text-[10px] font-normal text-[#6B8B78] tabular-nums">
                                ({row.region_id})
                              </span>
                            </button>
                          </td>
                          <td className="py-2.5 px-2.5 text-right font-semibold text-[#9E2F12] tabular-nums">
                            {formatHa(row.fire_loss_ha ?? 0, 1)}
                          </td>
                          <td className="py-2.5 px-2.5 hidden sm:table-cell">
                            <div className="flex items-center gap-2 tabular-nums">
                              <div className="w-16 h-1.5 rounded-full bg-[#D9D1B8] overflow-hidden">
                                <div
                                  className="h-full rounded-full bg-[#C8431C]"
                                  style={{ width: `${Math.min(100, share)}%` }}
                                />
                              </div>
                              <span className="text-[11px] text-[#355044]">{share.toFixed(0)}%</span>
                            </div>
                          </td>
                          <td className="py-2.5 pl-2.5 text-right text-[#6B8B78] tabular-nums">
                            {row.peak_year ? `${row.peak_year} (${formatHa(row.peak_year_ha ?? 0, 1)})` : '—'}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="border-y border-[#6B8B78]/20 py-6 text-xs text-[#6B8B78]">
                No hay municipios que coincidan con el umbral seleccionado en este periodo.
              </div>
            )}
          </div>
        </section>

        {fireMap && (
          <section className="space-y-3.5">
            <div className="space-y-1">
              <div className="h-1 w-8 rounded-full bg-[#E0643A]" />
              <h2 className="font-['Outfit',sans-serif] text-lg font-medium text-[#1B2A24]">
                Ubicación interactiva de zonas incendiadas (satélite / 30 m)
                {fireRasterLayer ? ` hasta ${fireRasterLayer.year}` : ''}
              </h2>
              <p className="text-xs text-[#6B8B78]">
                Acércate o cambia al mapa base Satélite para inspeccionar directamente cada polígono quemado a 30 m sobre el terreno.
              </p>
            </div>
            <div className="relative h-[430px] overflow-hidden rounded-2xl border border-[#6B8B78]/20 bg-[#16251E] sm:h-[500px]">
              {fireMap}
            </div>
          </section>
        )}

        {/* 4. Compact Complementary Strip: Recent Thermal Anomalies (NASA FIRMS) & Weather Context */}
        <section className="border-t border-[#6B8B78]/25 pt-6 pb-4 space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="flex items-start gap-3 max-w-3xl text-xs">
              <div className="w-9 h-9 rounded-2xl bg-[#EAE4D3] text-[#9E2F12] flex items-center justify-center shrink-0 mt-0.5">
                <Satellite className="w-4 h-4" />
              </div>
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                    Contexto reciente de anomalías térmicas (NASA FIRMS) y clima en superficie
                  </h3>
                  <div className="inline-flex items-center gap-0.5 bg-[#D9D1B8] p-0.5 rounded-full text-[10px] font-semibold">
                    {(['24h', '48h', '7d'] as const).map((win) => (
                      <button
                        key={win}
                        type="button"
                        onClick={() => onChangeActiveWindow(win)}
                        className={`px-2 py-0.5 rounded-full transition-colors ${
                          activeWindow === win ? 'bg-[#355044] text-[#F4F1EA]' : 'text-[#355044]'
                        }`}
                      >
                        {win === '7d' ? '7 días' : win}
                      </button>
                    ))}
                  </div>
                </div>

                {isFirmsReady && activeFires ? (
                  <p className="text-[#6B8B78] leading-relaxed tabular-nums">
                    <strong className="text-[#1B2A24]">
                      {activeFires.region_hotspots_count} puntos de calor
                    </strong>{' '}
                    en {regionName} ({activeFires.state_total_hotspots} en todo el estado · {activeFires.affected_municipalities_count} municipios).
                    {leadHotspot && (
                      <>
                        {' '}Último foco destacado: {leadHotspot.municipality_name} ({leadHotspot.sensor},{' '}
                        <strong className="text-[#9E2F12]">{leadHotspot.frp_mw} MW</strong>).
                      </>
                    )}
                    {isWeatherReady && fireWeather && (
                      <span className="inline-flex flex-wrap items-center gap-2 ml-2 text-[#355044] font-medium">
                        <span className="inline-flex items-center gap-1">
                          <Thermometer className="w-3 h-3 text-[#E0643A]" />
                          {fireWeather.temperature_c} °C
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Droplets className="w-3 h-3 text-[#355044]" />
                          {fireWeather.relative_humidity_pct}% HR
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Wind className="w-3 h-3 text-[#6B8B78]" />
                          {fireWeather.wind_speed_kmh} km/h
                        </span>
                      </span>
                    )}
                  </p>
                ) : (
                  <p className="text-[#6B8B78]">
                    Telemetría reciente NASA FIRMS no disponible en este momento.
                  </p>
                )}

                <p className="text-[11px] text-[#6B8B78]">
                  {activeFires?.scientific_disclaimer ||
                    'Un punto de calor satelital (NASA FIRMS) detecta radiación infrarroja activa y requiere verificación en campo.'}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={onOpenMetadataModal}
                className="inline-flex items-center gap-1.5 rounded-full bg-[#D9D1B8] hover:bg-[#B9C8B2] text-[#1B2A24] px-4 py-2 text-xs font-semibold transition-colors"
              >
                <BookOpen className="w-3.5 h-3.5 text-[#355044]" />
                <span>Metodología y fuentes</span>
              </button>
              <button
                type="button"
                onClick={() => onOpenYearOnMap(effectiveYear, 'land_cover')}
                className="inline-flex items-center gap-1.5 rounded-full bg-[#355044] hover:bg-[#1B2A24] text-[#F4F1EA] px-4 py-2 text-xs font-semibold transition-colors"
              >
                <ShieldAlert className="w-3.5 h-3.5 text-[#A3C962]" />
                <span>Ir a cobertura satelital</span>
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};
