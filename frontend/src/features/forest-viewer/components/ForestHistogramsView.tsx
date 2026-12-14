import React, { useMemo, useState } from 'react';
import {
  BarChart3,
  TrendingUp,
  TrendingDown,
  Minus,
  Map as MapIcon,
  ShieldAlert,
  AlertTriangle,
  RefreshCw,
  Clock,
  ArrowUpRight,
  BookOpen,
  Layers,
  Filter,
} from 'lucide-react';
import type {
  AnnualStatsResponse,
  LegendClass,
  LossStatsResponse,
  MunicipalChangeItem,
  MunicipalChangeMapResponse,
  RegionSummary,
} from '../types/forest';

export interface ForestHistogramsViewProps {
  selectedMunicipality: RegionSummary | null;
  municipalities: RegionSummary[];
  selectedYear: number;
  rangeFrom: number;
  rangeTo: number;
  onChangeRange: (fromYear: number, toYear: number) => void;
  onSelectMunicipality: (code: string) => void;
  onSelectYear: (year: number) => void;
  onOpenYearOnMap: (year: number, indicator?: 'land_cover' | 'tree_cover_loss') => void;
  onOpenMetadataModal: () => void;
  onRetryStats: () => void;
  annualStats: AnnualStatsResponse | null;
  lossStats: LossStatsResponse | null;
  municipalChanges: MunicipalChangeMapResponse | null;
  legendClasses: LegendClass[];
  isLoadingStats: boolean;
}

type MetricSeriesKey = 'approved' | 'native' | 'plantation' | `class_${number}`;
type CompositionBarMode = 'forest_split' | 'territorial_share' | 'selected_metric';
type MunicipalRankingTab = 'deterioration' | 'advance' | 'bin';

interface AnnualPoint {
  year: number;
  valueHa: number | null;
  forestApprovedHa: number | null;
  nativeForestHa: number | null;
  plantationForestHa: number | null;
  nonForestValidHa: number | null;
  validClassifiedHa: number | null;
  nodataHa: number | null;
}

interface AnnualDeltaBar {
  fromYear: number;
  year: number;
  prevVal: number | null;
  currVal: number | null;
  deltaHa: number | null;
  deltaPct: number | null;
}

interface DistributionBin {
  id: string;
  label: string;
  shortLabel: string;
  minInclusive: number | null;
  maxExclusive: number | null;
  tone: 'loss_high' | 'loss_mid' | 'loss_low' | 'stable' | 'gain_low' | 'gain_mid' | 'gain_high';
  color: string;
  items: MunicipalChangeItem[];
}

const ALL_YEARS = Array.from({ length: 16 }, (_, idx) => 2010 + idx);

const MUNICIPAL_BINS_SPEC: Array<Omit<DistributionBin, 'items'>> = [
  {
    id: 'loss_high',
    label: 'Deterioro alto (< -200 ha)',
    shortLabel: '< -200',
    minInclusive: null,
    maxExclusive: -200,
    tone: 'loss_high',
    color: '#B8431D',
  },
  {
    id: 'loss_mid',
    label: 'Deterioro moderado (-200 a -50 ha)',
    shortLabel: '-200 a -50',
    minInclusive: -200,
    maxExclusive: -50,
    tone: 'loss_mid',
    color: '#E0643A',
  },
  {
    id: 'loss_low',
    label: 'Deterioro leve (-50 a -5 ha)',
    shortLabel: '-50 a -5',
    minInclusive: -50,
    maxExclusive: -5,
    tone: 'loss_low',
    color: '#EE9B7B',
  },
  {
    id: 'stable',
    label: 'Estable (-5 a +5 ha)',
    shortLabel: '-5 a +5',
    minInclusive: -5,
    maxExclusive: 5,
    tone: 'stable',
    color: '#B9C8B2',
  },
  {
    id: 'gain_low',
    label: 'Avance leve (+5 a +50 ha)',
    shortLabel: '+5 a +50',
    minInclusive: 5,
    maxExclusive: 50,
    tone: 'gain_low',
    color: '#82A890',
  },
  {
    id: 'gain_mid',
    label: 'Avance moderado (+50 a +200 ha)',
    shortLabel: '+50 a +200',
    minInclusive: 50,
    maxExclusive: 200,
    tone: 'gain_mid',
    color: '#527E67',
  },
  {
    id: 'gain_high',
    label: 'Avance notable (>= +200 ha)',
    shortLabel: '>= +200',
    minInclusive: 200,
    maxExclusive: null,
    tone: 'gain_high',
    color: '#355044',
  },
];

function getHansenEpochColor(year: number): string {
  if (year <= 2014) return '#f59e0b';
  if (year <= 2019) return '#ea580c';
  return '#dc2626';
}

function formatAxisHa(val: number, signed = false): string {
  const abs = Math.abs(val);
  const sign = signed ? (val > 0 ? '+' : val < 0 ? '-' : '') : val < 0 ? '-' : '';
  if (abs >= 1000000) {
    return `${sign}${(abs / 1000000).toLocaleString('es-MX', { maximumFractionDigits: 1 })}M`;
  }
  if (abs >= 10000) {
    return `${sign}${(abs / 1000).toLocaleString('es-MX', { maximumFractionDigits: 0 })}k`;
  }
  if (abs >= 1000) {
    return `${sign}${(abs / 1000).toLocaleString('es-MX', { maximumFractionDigits: 1 })}k`;
  }
  if (abs >= 10 || abs === 0) {
    return `${sign}${Math.round(abs).toLocaleString('es-MX')}`;
  }
  return `${sign}${abs.toLocaleString('es-MX', { maximumFractionDigits: 1 })}`;
}

function formatSignedHa(val: number, digits = 1): string {
  const prefix = val > 0 ? '+' : '';
  return `${prefix}${val.toLocaleString('es-MX', { maximumFractionDigits: digits })} ha`;
}

function formatHa(val: number, digits = 1): string {
  return `${val.toLocaleString('es-MX', { maximumFractionDigits: digits })} ha`;
}

export const ForestHistogramsView: React.FC<ForestHistogramsViewProps> = ({
  selectedMunicipality,
  municipalities,
  selectedYear,
  rangeFrom,
  rangeTo,
  onChangeRange,
  onSelectMunicipality,
  onSelectYear,
  onOpenYearOnMap,
  onOpenMetadataModal,
  onRetryStats,
  annualStats,
  lossStats,
  municipalChanges,
  legendClasses,
  isLoadingStats,
}) => {
  const [selectedMetric, setSelectedMetric] = useState<MetricSeriesKey>('approved');
  const [compositionMode, setCompositionMode] = useState<CompositionBarMode>('forest_split');
  const [hoveredDeltaYear, setHoveredDeltaYear] = useState<number | null>(null);
  const [hoveredStockYear, setHoveredStockYear] = useState<number | null>(null);
  const [hoveredLossYear, setHoveredLossYear] = useState<number | null>(null);
  const [selectedBinId, setSelectedBinId] = useState<string | null>(null);
  const [rankingTab, setRankingTab] = useState<MunicipalRankingTab>('deterioration');

  const safeFrom = Math.max(2010, Math.min(2024, Math.min(rangeFrom, rangeTo)));
  const safeTo = Math.max(safeFrom + 1, Math.min(2025, Math.max(rangeFrom, rangeTo)));
  const effectiveSelectedYear = Math.min(safeTo, Math.max(safeFrom, selectedYear));

  const regionName = selectedMunicipality?.name || annualStats?.region_name || 'Estado de México';
  const regionCode = selectedMunicipality?.inegi_code || annualStats?.region_id || '15';
  const totalAreaHa = selectedMunicipality?.area_ha ?? 0;

  const sortedMunicipalities = useMemo(
    () => [...municipalities].sort((a, b) => a.name.localeCompare(b.name, 'es-MX')),
    [municipalities]
  );

  // Present MapBiomas classes (excluding class 27 no-data) for the series selector
  const availableClasses = useMemo(() => {
    const presentCodes = new Set<number>();
    for (const yr of annualStats?.series || []) {
      for (const c of yr.classes) {
        if (c.code !== 27 && c.area_ha !== null && c.area_ha !== undefined && c.area_ha > 0) {
          presentCodes.add(c.code);
        }
      }
    }
    if (legendClasses.length > 0) {
      return legendClasses.filter((lc) => presentCodes.has(lc.code));
    }
    const fallback = new Map<number, { code: number; name_es: string; hex_color: string }>();
    for (const yr of annualStats?.series || []) {
      for (const c of yr.classes) {
        if (presentCodes.has(c.code) && !fallback.has(c.code)) {
          fallback.set(c.code, { code: c.code, name_es: c.name_es, hex_color: c.hex_color });
        }
      }
    }
    return Array.from(fallback.values());
  }, [annualStats, legendClasses]);

  const metricMeta = useMemo(() => {
    if (selectedMetric === 'approved') {
      return {
        label: 'Cobertura Forestal Aprobada (probosque-v1.0)',
        shortLabel: 'Cobertura Forestal Aprobada',
        color: '#355044',
      };
    }
    if (selectedMetric === 'native') {
      return {
        label: 'Bosque Nativo Exclusivo (clases 88, 89 y 3)',
        shortLabel: 'Bosque Nativo',
        color: '#2F6F4E',
      };
    }
    if (selectedMetric === 'plantation') {
      return {
        label: 'Plantación Forestal (clase 9, no nativo)',
        shortLabel: 'Plantación Forestal',
        color: '#7A5900',
      };
    }
    const code = Number(selectedMetric.replace('class_', ''));
    const found = availableClasses.find((c) => c.code === code);
    return {
      label: found ? `${found.name_es} (clase ${found.code})` : `Clase ${code}`,
      shortLabel: found ? found.name_es : `Clase ${code}`,
      color: found?.hex_color || '#355044',
    };
  }, [selectedMetric, availableClasses]);

  // Build ordered MapBiomas annual series for the selected window
  const annualPoints = useMemo<AnnualPoint[]>(() => {
    if (!annualStats?.series?.length) return [];
    const byYear = new Map(annualStats.series.map((s) => [s.year, s]));
    const rows: AnnualPoint[] = [];

    for (let yr = safeFrom; yr <= safeTo; yr += 1) {
      const s = byYear.get(yr);
      if (!s) {
        rows.push({
          year: yr,
          valueHa: null,
          forestApprovedHa: null,
          nativeForestHa: null,
          plantationForestHa: null,
          nonForestValidHa: null,
          validClassifiedHa: null,
          nodataHa: null,
        });
        continue;
      }

      const forestApprovedHa = s.total_forest_approved_ha ?? null;
      const nativeForestHa =
        s.native_forest_ha !== undefined && s.native_forest_ha !== null
          ? s.native_forest_ha
          : forestApprovedHa !== null
          ? s.classes
              .filter((c) => c.is_forest_approved && c.code !== 9)
              .reduce((acc, c) => acc + (c.area_ha ?? 0), 0)
          : null;
      const plantationForestHa =
        s.plantation_forest_ha !== undefined && s.plantation_forest_ha !== null
          ? s.plantation_forest_ha
          : forestApprovedHa !== null
          ? s.classes
              .filter((c) => c.code === 9)
              .reduce((acc, c) => acc + (c.area_ha ?? 0), 0)
          : null;
      const nodataHa =
        s.nodata_area_ha !== undefined && s.nodata_area_ha !== null
          ? s.nodata_area_ha
          : s.classes.find((c) => c.code === 27)?.area_ha ?? 0;
      const validClassifiedHa =
        s.valid_classified_ha !== undefined && s.valid_classified_ha !== null
          ? s.valid_classified_ha
          : forestApprovedHa !== null
          ? s.classes
              .filter((c) => c.code !== 27)
              .reduce((acc, c) => acc + (c.area_ha ?? 0), 0)
          : null;
      const nonForestValidHa =
        validClassifiedHa !== null && forestApprovedHa !== null
          ? Math.max(0, validClassifiedHa - forestApprovedHa)
          : null;

      let valueHa: number | null = null;
      if (selectedMetric === 'approved') {
        valueHa = forestApprovedHa;
      } else if (selectedMetric === 'native') {
        valueHa = nativeForestHa;
      } else if (selectedMetric === 'plantation') {
        valueHa = plantationForestHa;
      } else {
        const code = Number(selectedMetric.replace('class_', ''));
        const cls = s.classes.find((c) => c.code === code);
        valueHa = cls?.area_ha !== undefined ? cls.area_ha : null;
      }

      rows.push({
        year: yr,
        valueHa,
        forestApprovedHa,
        nativeForestHa,
        plantationForestHa,
        nonForestValidHa,
        validClassifiedHa,
        nodataHa,
      });
    }

    return rows;
  }, [annualStats, safeFrom, safeTo, selectedMetric]);

  // Inter-annual net change bars (Avance vs Deterioro año a año)
  const deltaBars = useMemo<AnnualDeltaBar[]>(() => {
    const bars: AnnualDeltaBar[] = [];
    for (let i = 1; i < annualPoints.length; i += 1) {
      const prev = annualPoints[i - 1];
      const curr = annualPoints[i];
      const deltaHa =
        prev.valueHa !== null && curr.valueHa !== null ? curr.valueHa - prev.valueHa : null;
      const deltaPct =
        deltaHa !== null && prev.valueHa !== null && prev.valueHa > 0
          ? (deltaHa / prev.valueHa) * 100
          : null;
      bars.push({
        fromYear: prev.year,
        year: curr.year,
        prevVal: prev.valueHa,
        currVal: curr.valueHa,
        deltaHa,
        deltaPct,
      });
    }
    return bars;
  }, [annualPoints]);

  const isAnnualReady = annualStats?.data_status === 'ready' && annualPoints.some((p) => p.valueHa !== null);
  const isAnnualUnavailable = annualStats?.data_status === 'unavailable';

  // Period summary metrics (MapBiomas)
  const periodSummary = useMemo(() => {
    const startPt = annualPoints[0];
    const endPt = annualPoints[annualPoints.length - 1];
    const startVal = startPt?.valueHa ?? null;
    const endVal = endPt?.valueHa ?? null;
    const netDeltaHa = startVal !== null && endVal !== null ? endVal - startVal : null;
    const netDeltaPctText =
      startVal === null || endVal === null || startVal <= 0
        ? 'No aplica / No disponible'
        : `${((endVal - startVal) / startVal) * 100 >= 0 ? '+' : ''}${(
            ((endVal - startVal) / startVal) *
            100
          ).toFixed(2)}%`;

    const validDeltas = deltaBars.filter((d): d is AnnualDeltaBar & { deltaHa: number } => d.deltaHa !== null);
    const advanceYears = validDeltas.filter((d) => d.deltaHa > 0.05).length;
    const deteriorationYears = validDeltas.filter((d) => d.deltaHa < -0.05).length;
    const flatYears = validDeltas.length - advanceYears - deteriorationYears;

    const worstDeterioration = validDeltas.reduce<
      (AnnualDeltaBar & { deltaHa: number }) | null
    >((best, cur) => (cur.deltaHa < 0 && (!best || cur.deltaHa < best.deltaHa) ? cur : best), null);

    const bestAdvance = validDeltas.reduce<(AnnualDeltaBar & { deltaHa: number }) | null>(
      (best, cur) => (cur.deltaHa > 0 && (!best || cur.deltaHa > best.deltaHa) ? cur : best),
      null
    );

    const endForestPct =
      endPt?.validClassifiedHa && endPt.validClassifiedHa > 0 && endPt.valueHa !== null
        ? (endPt.valueHa / endPt.validClassifiedHa) * 100
        : null;

    return {
      startVal,
      endVal,
      netDeltaHa,
      netDeltaPctText,
      advanceYears,
      deteriorationYears,
      flatYears,
      totalIntervals: validDeltas.length,
      worstDeterioration,
      bestAdvance,
      endForestPct,
      endNodataHa: endPt?.nodataHa ?? 0,
    };
  }, [annualPoints, deltaBars]);

  // Divergent Histogram SVG geometry
  const deltaSvg = useMemo(() => {
    const width = 780;
    const height = 276;
    const padLeft = 64;
    const padRight = 18;
    const padTop = 26;
    const padBottom = 38;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const validAbs = deltaBars
      .map((d) => (d.deltaHa !== null ? Math.abs(d.deltaHa) : 0))
      .filter((v) => v > 0);
    const maxAbs = validAbs.length > 0 ? Math.max(...validAbs) * 1.18 : 10;
    const zeroY = padTop + plotH / 2;
    const halfH = plotH / 2;
    const slotW = deltaBars.length > 0 ? plotW / deltaBars.length : plotW;
    const barW = Math.min(34, Math.max(10, slotW * 0.62));

    return { width, height, padLeft, padRight, padTop, padBottom, plotW, plotH, maxAbs, zeroY, halfH, slotW, barW };
  }, [deltaBars]);

  const activeDeltaBar = useMemo(() => {
    const targetYear = hoveredDeltaYear ?? effectiveSelectedYear;
    return (
      deltaBars.find((b) => b.year === targetYear) ||
      deltaBars[deltaBars.length - 1] ||
      null
    );
  }, [deltaBars, hoveredDeltaYear, effectiveSelectedYear]);

  // Annual Stock Histogram SVG geometry (base 0 ha always!)
  const stockSvg = useMemo(() => {
    const width = 640;
    const height = 248;
    const padLeft = 62;
    const padRight = 14;
    const padTop = 20;
    const padBottom = 34;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const totals = annualPoints
      .map((p) => {
        if (compositionMode === 'territorial_share') {
          return p.validClassifiedHa ?? 0;
        }
        if (compositionMode === 'selected_metric') {
          return p.valueHa ?? 0;
        }
        return p.forestApprovedHa ?? 0;
      })
      .filter((v) => v > 0);

    const maxHa = totals.length > 0 ? Math.max(...totals) * 1.12 : 100;
    const avgHa = totals.length > 0 ? totals.reduce((a, b) => a + b, 0) / totals.length : null;
    const slotW = annualPoints.length > 0 ? plotW / annualPoints.length : plotW;
    const barW = Math.min(30, Math.max(8, slotW * 0.64));

    return { width, height, padLeft, padRight, padTop, padBottom, plotW, plotH, maxHa, avgHa, slotW, barW };
  }, [annualPoints, compositionMode]);

  const activeStockPoint = useMemo(() => {
    const targetYear = hoveredStockYear ?? effectiveSelectedYear;
    return (
      annualPoints.find((p) => p.year === targetYear) ||
      annualPoints[annualPoints.length - 1] ||
      null
    );
  }, [annualPoints, hoveredStockYear, effectiveSelectedYear]);

  // Hansen GFC v1.13 independent gross tree cover loss series (RN-05 / RN-06)
  const isLossReady = lossStats?.data_status === 'ready';
  const isLossUnavailable = lossStats?.data_status === 'unavailable';

  const lossPoints = useMemo(() => {
    if (!lossStats?.series?.length) return [];
    const byYear = new Map(lossStats.series.map((s) => [s.year, s.gross_tree_cover_loss_ha ?? null]));
    const rows: Array<{ year: number; lossHa: number | null }> = [];
    for (let yr = safeFrom; yr <= safeTo; yr += 1) {
      rows.push({ year: yr, lossHa: byYear.has(yr) ? byYear.get(yr) ?? null : null });
    }
    return rows;
  }, [lossStats, safeFrom, safeTo]);

  const lossSummary = useMemo(() => {
    const valid = lossPoints.filter((p): p is { year: number; lossHa: number } => p.lossHa !== null);
    const totalHa = valid.reduce((acc, p) => acc + p.lossHa, 0);
    const avgHa = valid.length > 0 ? totalHa / valid.length : null;
    const peak = valid.reduce<{ year: number; lossHa: number } | null>(
      (best, cur) => (!best || cur.lossHa > best.lossHa ? cur : best),
      null
    );
    const maxHa = valid.length > 0 ? Math.max(...valid.map((p) => p.lossHa), 1) * 1.15 : 100;
    return { totalHa, avgHa, peak, maxHa, validCount: valid.length };
  }, [lossPoints]);

  const activeLossPoint = useMemo(() => {
    const targetYear = hoveredLossYear ?? effectiveSelectedYear;
    return (
      lossPoints.find((p) => p.year === targetYear) ||
      lossPoints[lossPoints.length - 1] ||
      null
    );
  }, [lossPoints, hoveredLossYear, effectiveSelectedYear]);

  // Municipal Distribution Histogram (125 municipalities net forest change)
  const isMunicipalReady =
    municipalChanges?.data_status === 'ready' && (municipalChanges.items?.length ?? 0) > 0;
  const isMunicipalUnavailable = municipalChanges?.data_status === 'unavailable';

  const municipalDistribution = useMemo(() => {
    const bins: DistributionBin[] = MUNICIPAL_BINS_SPEC.map((spec) => ({ ...spec, items: [] }));
    const validItems: Array<MunicipalChangeItem & { delta_forest_ha: number }> = [];
    let nodataCount = 0;

    for (const item of municipalChanges?.items || []) {
      if (item.delta_forest_ha === null || item.delta_forest_ha === undefined || item.change_category === 'nodata') {
        nodataCount += 1;
        continue;
      }
      const typed = { ...item, delta_forest_ha: item.delta_forest_ha };
      validItems.push(typed);
      const targetBin = bins.find((b) => {
        const geMin = b.minInclusive === null || typed.delta_forest_ha >= b.minInclusive;
        const ltMax = b.maxExclusive === null || typed.delta_forest_ha < b.maxExclusive;
        return geMin && ltMax;
      });
      if (targetBin) {
        targetBin.items.push(typed);
      }
    }

    const lossCount = validItems.filter((i) => i.change_category === 'loss').length;
    const stableCount = validItems.filter((i) => i.change_category === 'stable').length;
    const gainCount = validItems.filter((i) => i.change_category === 'gain').length;
    const maxBinCount = Math.max(1, ...bins.map((b) => b.items.length));

    const topDeterioration = [...validItems]
      .filter((i) => i.delta_forest_ha < 0)
      .sort((a, b) => a.delta_forest_ha - b.delta_forest_ha)
      .slice(0, 6);

    const topAdvance = [...validItems]
      .filter((i) => i.delta_forest_ha > 0)
      .sort((a, b) => b.delta_forest_ha - a.delta_forest_ha)
      .slice(0, 6);

    const selectedMuniBinId =
      regionCode !== '15'
        ? bins.find((b) => b.items.some((i) => i.region_id === regionCode))?.id || null
        : null;

    return {
      bins,
      validCount: validItems.length,
      nodataCount,
      lossCount,
      stableCount,
      gainCount,
      maxBinCount,
      topDeterioration,
      topAdvance,
      selectedMuniBinId,
    };
  }, [municipalChanges, regionCode]);

  const activeBin = selectedBinId
    ? municipalDistribution.bins.find((b) => b.id === selectedBinId) || null
    : null;

  const rankingItems = useMemo(() => {
    if (rankingTab === 'bin' && activeBin) {
      return [...activeBin.items]
        .filter((i): i is MunicipalChangeItem & { delta_forest_ha: number } => i.delta_forest_ha !== null)
        .sort((a, b) => Math.abs(b.delta_forest_ha) - Math.abs(a.delta_forest_ha))
        .slice(0, 8);
    }
    if (rankingTab === 'advance') return municipalDistribution.topAdvance;
    return municipalDistribution.topDeterioration;
  }, [rankingTab, activeBin, municipalDistribution]);

  const maxRankingAbs = useMemo(() => {
    const vals = rankingItems.map((i) => Math.abs(i.delta_forest_ha || 0));
    return Math.max(1, ...vals);
  }, [rankingItems]);

  const handleSelectBin = (binId: string) => {
    if (selectedBinId === binId) {
      setSelectedBinId(null);
      setRankingTab('deterioration');
    } else {
      setSelectedBinId(binId);
      setRankingTab('bin');
    }
  };

  return (
    <div
      className="flex-1 overflow-y-auto overflow-x-hidden bg-[#F4F1EA] text-[#1B2A24] font-['Plus_Jakarta_Sans',sans-serif]"
      aria-label="Vista de histogramas de avance y deterioro forestal"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-10">
        {/* 1. Editorial Header & Sculpted Controls Well */}
        <section className="space-y-6">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-5">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-xs text-[#6B8B78]">
                <span className="inline-flex items-center gap-1.5 font-semibold text-[#355044]">
                  <BarChart3 className="w-3.5 h-3.5 text-[#E0643A]" />
                  <span>Histogramas de avance y deterioro</span>
                </span>
                <span>·</span>
                <span>MapBiomas Col. 1.0 y Hansen GFC v1.13 (30 m)</span>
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
                  {totalAreaHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
                </strong>
                {' · '}
                Periodo analizado: <strong className="text-[#1B2A24] font-semibold">{safeFrom}–{safeTo}</strong>
              </p>
            </div>

            {/* Single Recessed Clay Well for Territory, Period & Map Return */}
            <div className="rounded-3xl bg-[#EAE4D3] p-3 sm:p-3.5 shadow-[inset_4px_4px_10px_rgba(107,139,120,0.18),inset_-4px_-4px_10px_rgba(255,255,255,0.85)] flex flex-wrap items-center gap-2.5">
              <label className="flex items-center gap-1.5 text-xs text-[#6B8B78]">
                <span className="sr-only">Seleccionar territorio</span>
                <select
                  aria-label="Territorio analizado"
                  value={regionCode}
                  onChange={(e) => onSelectMunicipality(e.target.value)}
                  className="rounded-full bg-[#F4F1EA] border border-[#6B8B78]/25 px-3 py-1.5 text-xs font-semibold text-[#1B2A24] focus:outline-none focus:ring-2 focus:ring-[#355044]/40 max-w-[210px]"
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
                  aria-label="Año inicial del periodo"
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
                  aria-label="Año final del periodo"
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
                onClick={() => onOpenYearOnMap(effectiveSelectedYear, 'land_cover')}
                className="inline-flex items-center gap-1.5 rounded-full bg-[#355044] hover:bg-[#1B2A24] text-[#F4F1EA] px-3.5 py-1.5 text-xs font-semibold transition-colors shadow-xs"
              >
                <MapIcon className="w-3.5 h-3.5 text-[#A3C962]" />
                <span>Ver mapa ({effectiveSelectedYear})</span>
              </button>
            </div>
          </div>

          {/* Open-Air Editorial Verdict Strip (No Cloned Cards) */}
          {isLoadingStats && !isAnnualReady ? (
            <div className="border-y border-[#6B8B78]/20 py-5 flex items-center gap-3 text-xs text-[#6B8B78] animate-pulse">
              <div className="w-8 h-8 rounded-xl bg-[#D9D1B8]" />
              <div className="space-y-1.5 flex-1">
                <div className="h-3.5 w-56 rounded bg-[#D9D1B8]" />
                <div className="h-3 w-80 rounded bg-[#D9D1B8]/70" />
              </div>
            </div>
          ) : isAnnualUnavailable ? (
            <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/35 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-[#E0643A] shrink-0 mt-0.5" />
                <div className="space-y-0.5">
                  <h2 className="font-semibold text-[#1B2A24]">
                    Servicio estadístico de cobertura (MapBiomas) no disponible temporalmente
                  </h2>
                  <p className="text-[#6B8B78]">
                    No fue posible consultar las series multitemporales de {regionName} ({regionCode}). La falta de respuesta no equivale a cero cobertura forestal.
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={onRetryStats}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#E0643A] hover:bg-[#c9532b] text-white font-semibold shrink-0"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Reintentar consulta</span>
              </button>
            </div>
          ) : !isAnnualReady ? (
            <div className="rounded-2xl bg-[#EAE4D3] border border-[#6B8B78]/20 p-4 flex items-center gap-3 text-xs">
              <Clock className="w-5 h-5 text-[#E0643A] shrink-0" />
              <div>
                <h2 className="font-semibold text-[#1B2A24]">Serie anual en cola de ingesta</h2>
                <p className="text-[#6B8B78]">
                  Aún no hay registros anuales de MapBiomas cargados para {regionName} ({regionCode}) en el periodo {safeFrom}–{safeTo}.
                </p>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 border-y border-[#6B8B78]/20 py-5 lg:divide-x lg:divide-[#6B8B78]/20">
              {/* Verdict 1: Net Balance */}
              <div className="space-y-1">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Balance neto {safeFrom}→{safeTo} ({metricMeta.shortLabel})
                </span>
                <div className="flex items-baseline gap-2 flex-wrap">
                  <span
                    className={`font-['Outfit',sans-serif] text-3xl sm:text-4xl font-light tracking-tight tabular-nums ${
                      periodSummary.netDeltaHa === null
                        ? 'text-[#6B8B78]'
                        : periodSummary.netDeltaHa > 0
                        ? 'text-[#355044]'
                        : periodSummary.netDeltaHa < 0
                        ? 'text-[#E0643A]'
                        : 'text-[#1B2A24]'
                    }`}
                  >
                    {periodSummary.netDeltaHa !== null ? formatSignedHa(periodSummary.netDeltaHa, 1) : 'Sin dato'}
                  </span>
                  <span
                    className={`text-xs font-semibold px-2 py-0.5 rounded-full tabular-nums ${
                      periodSummary.netDeltaPctText.startsWith('+')
                        ? 'bg-[#B9C8B2]/70 text-[#1B2A24]'
                        : periodSummary.netDeltaPctText.startsWith('-')
                        ? 'bg-[#F9DFD5] text-[#B8431D]'
                        : 'bg-[#D9D1B8] text-[#6B8B78]'
                    }`}
                  >
                    {periodSummary.netDeltaPctText}
                  </span>
                </div>
                <span className="text-[11px] text-[#6B8B78] inline-flex items-center gap-1">
                  {periodSummary.netDeltaHa !== null && periodSummary.netDeltaHa > 0 ? (
                    <>
                      <TrendingUp className="w-3.5 h-3.5 text-[#355044]" />
                      <span>Avance neto acumulado en el periodo</span>
                    </>
                  ) : periodSummary.netDeltaHa !== null && periodSummary.netDeltaHa < 0 ? (
                    <>
                      <TrendingDown className="w-3.5 h-3.5 text-[#E0643A]" />
                      <span>Deterioro neto acumulado en el periodo</span>
                    </>
                  ) : (
                    <>
                      <Minus className="w-3.5 h-3.5 text-[#6B8B78]" />
                      <span>Sin variación neta registrada</span>
                    </>
                  )}
                </span>
              </div>

              {/* Verdict 2: Annual Cadence (Advance vs Deterioration intervals) */}
              <div className="space-y-2 lg:pl-6">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Ritmo interanual ({periodSummary.totalIntervals} transiciones)
                </span>
                <div className="flex items-baseline gap-3 tabular-nums">
                  <div>
                    <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#355044]">
                      {periodSummary.advanceYears}
                    </span>
                    <span className="text-xs text-[#6B8B78] ml-1">avance</span>
                  </div>
                  <span className="text-[#6B8B78]/40">/</span>
                  <div>
                    <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#E0643A]">
                      {periodSummary.deteriorationYears}
                    </span>
                    <span className="text-xs text-[#6B8B78] ml-1">deterioro</span>
                  </div>
                </div>
                {periodSummary.totalIntervals > 0 && (
                  <div className="h-2 w-full rounded-full overflow-hidden bg-[#D9D1B8] flex">
                    <div
                      className="h-full bg-[#355044]"
                      style={{
                        width: `${(periodSummary.advanceYears / periodSummary.totalIntervals) * 100}%`,
                      }}
                      title={`${periodSummary.advanceYears} cortes con avance`}
                    />
                    <div
                      className="h-full bg-[#B9C8B2]"
                      style={{
                        width: `${(periodSummary.flatYears / periodSummary.totalIntervals) * 100}%`,
                      }}
                      title={`${periodSummary.flatYears} cortes estables`}
                    />
                    <div
                      className="h-full bg-[#E0643A]"
                      style={{
                        width: `${(periodSummary.deteriorationYears / periodSummary.totalIntervals) * 100}%`,
                      }}
                      title={`${periodSummary.deteriorationYears} cortes con deterioro`}
                    />
                  </div>
                )}
              </div>

              {/* Verdict 3: Peak Deterioration & Peak Advance Years */}
              <div className="space-y-1.5 lg:pl-6">
                <span className="text-xs font-medium text-[#6B8B78] block">Extremos interanuales</span>
                <div className="space-y-1 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[#6B8B78]">Mayor deterioro:</span>
                    {periodSummary.worstDeterioration ? (
                      <button
                        type="button"
                        onClick={() => onSelectYear(periodSummary.worstDeterioration!.year)}
                        className="font-semibold text-[#E0643A] hover:underline tabular-nums"
                      >
                        {periodSummary.worstDeterioration.year} ({formatSignedHa(periodSummary.worstDeterioration.deltaHa, 1)})
                      </button>
                    ) : (
                      <span className="text-[#6B8B78]">Sin caídas</span>
                    )}
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[#6B8B78]">Mayor avance:</span>
                    {periodSummary.bestAdvance ? (
                      <button
                        type="button"
                        onClick={() => onSelectYear(periodSummary.bestAdvance!.year)}
                        className="font-semibold text-[#355044] hover:underline tabular-nums"
                      >
                        {periodSummary.bestAdvance.year} ({formatSignedHa(periodSummary.bestAdvance.deltaHa, 1)})
                      </button>
                    ) : (
                      <span className="text-[#6B8B78]">Sin avances</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Verdict 4: End Year Surface & Data Quality */}
              <div className="space-y-1 lg:pl-6">
                <span className="text-xs font-medium text-[#6B8B78] block">
                  Superficie en {safeTo} (MapBiomas)
                </span>
                <div className="flex items-baseline gap-2 flex-wrap">
                  <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#1B2A24] tabular-nums">
                    {periodSummary.endVal !== null ? formatHa(periodSummary.endVal, 1) : 'Sin dato'}
                  </span>
                  {periodSummary.endForestPct !== null && (
                    <span className="text-xs font-semibold text-[#355044] bg-[#D9D1B8] px-2 py-0.5 rounded-full tabular-nums">
                      {periodSummary.endForestPct.toFixed(1)}%
                    </span>
                  )}
                </div>
                <span className="text-[11px] text-[#6B8B78] block tabular-nums">
                  Inicio ({safeFrom}): {periodSummary.startVal !== null ? formatHa(periodSummary.startVal, 1) : '—'}
                  {' · '}Sin obs. (27): {formatHa(periodSummary.endNodataHa, 1)}
                </span>
              </div>
            </div>
          )}
        </section>

        {/* 2. Protagonist Chart: Divergent Inter-Annual Advance / Deterioration Histogram */}
        {isAnnualReady && (
          <section className="space-y-4">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
              <div className="space-y-1">
                <div className="h-1 w-8 rounded-full bg-[#E0643A]" />
                <h2 className="font-['Outfit',sans-serif] text-lg sm:text-xl font-medium text-[#1B2A24]">
                  Histograma de variación anual neta: avance frente a deterioro ({safeFrom}–{safeTo})
                </h2>
                <p className="text-xs text-[#6B8B78]">
                  Cada barra muestra cuántas hectáreas ganó o perdió {regionName} respecto al año inmediato anterior (MapBiomas Col. 1.0). Haz clic en una columna para inspeccionarla o abrir ese año en el mapa.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                <label className="flex items-center gap-1.5 text-xs text-[#6B8B78]">
                  <Layers className="w-3.5 h-3.5 text-[#355044]" />
                  <select
                    aria-label="Serie para histograma de variación anual"
                    value={selectedMetric}
                    onChange={(e) => setSelectedMetric(e.target.value as MetricSeriesKey)}
                    className="rounded-full bg-[#EAE4D3] border border-[#6B8B78]/25 px-3 py-1.5 text-xs font-semibold text-[#1B2A24] focus:outline-none focus:ring-2 focus:ring-[#355044]/40"
                  >
                    <option value="approved">Cobertura Forestal Aprobada (probosque-v1.0)</option>
                    <option value="native">Bosque Nativo Exclusivo (88, 89, 3)</option>
                    <option value="plantation">Plantación Forestal (clase 9)</option>
                    {availableClasses.map((c) => (
                      <option key={c.code} value={`class_${c.code}`}>
                        {c.name_es} (clase {c.code})
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            </div>

            <div className="rounded-3xl bg-[#EAE4D3]/75 border border-[#6B8B78]/20 p-4 sm:p-5 space-y-4">
              {/* Inline Legend */}
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="inline-flex items-center gap-1.5 text-[#1B2A24] font-medium">
                    <span className="w-3 h-3 rounded-sm bg-[#355044]" />
                    <span>Avance neto (+ha)</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[#1B2A24] font-medium">
                    <span className="w-3 h-3 rounded-sm bg-[#E0643A]" />
                    <span>Deterioro neto (-ha)</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[#6B8B78]">
                    <span className="w-4 h-0.5 bg-[#1B2A24]/50" />
                    <span>Eje neutral (0 ha)</span>
                  </span>
                </div>
                <span className="text-[11px] font-semibold text-[#355044] bg-[#D9D1B8] px-2.5 py-0.5 rounded-full">
                  MapBiomas México Col. 1.0 · CC BY 4.0
                </span>
              </div>

              {/* Divergent SVG Histogram (contained horizontal scroll on narrow mobile keeps labels legible) */}
              <div className="w-full overflow-x-auto pb-1">
                <svg
                  viewBox={`0 0 ${deltaSvg.width} ${deltaSvg.height}`}
                  className="w-full min-w-[560px] h-auto max-h-[296px] overflow-visible select-none"
                  role="img"
                  aria-label={`Histograma divergente de avance y deterioro anual en hectáreas de ${safeFrom} a ${safeTo} para ${metricMeta.label}`}
                >
                  {/* Symmetric Gridlines (+max, +half, 0, -half, -max) */}
                  {[1, 0.5, 0, -0.5, -1].map((ratio) => {
                    const yVal = ratio * deltaSvg.maxAbs;
                    const yPos = deltaSvg.zeroY - ratio * deltaSvg.halfH;
                    const isZero = ratio === 0;
                    return (
                      <g key={ratio}>
                        <line
                          x1={deltaSvg.padLeft}
                          y1={yPos}
                          x2={deltaSvg.width - deltaSvg.padRight}
                          y2={yPos}
                          stroke={isZero ? '#1B2A24' : '#6B8B78'}
                          strokeOpacity={isZero ? 0.48 : 0.2}
                          strokeWidth={isZero ? 1.4 : 1}
                          strokeDasharray={isZero ? undefined : '3 3'}
                        />
                        <text
                          x={deltaSvg.padLeft - 8}
                          y={yPos + 4}
                          textAnchor="end"
                          className={`text-[11px] tabular-nums ${
                            isZero ? 'fill-[#1B2A24] font-semibold' : 'fill-[#6B8B78]'
                          }`}
                        >
                          {isZero ? '0 ha' : formatAxisHa(yVal, true)}
                        </text>
                      </g>
                    );
                  })}

                  {/* Vertical Divergent Columns */}
                  {deltaBars.map((bar, idx) => {
                    const slotX = deltaSvg.padLeft + idx * deltaSvg.slotW;
                    const barX = slotX + (deltaSvg.slotW - deltaSvg.barW) / 2;
                    const isSelected = bar.year === effectiveSelectedYear;
                    const isHovered = bar.year === hoveredDeltaYear;
                    const isPeakPos = periodSummary.bestAdvance?.year === bar.year;
                    const isPeakNeg = periodSummary.worstDeterioration?.year === bar.year;

                    const val = bar.deltaHa;
                    const isFlatZero = val !== null && Math.abs(val) < 0.05;
                    const magH =
                      val !== null
                        ? isFlatZero
                          ? 2
                          : Math.max(3, (Math.abs(val) / deltaSvg.maxAbs) * deltaSvg.halfH)
                        : 0;
                    const isPos = val !== null && val >= 0;
                    const barY = isFlatZero
                      ? deltaSvg.zeroY - 1
                      : isPos
                      ? deltaSvg.zeroY - magH
                      : deltaSvg.zeroY;
                    const barColor =
                      val === null || isFlatZero
                        ? '#6B8B78'
                        : isPos
                        ? isSelected || isHovered
                          ? '#1B2A24'
                          : '#355044'
                        : isSelected || isHovered
                        ? '#B8431D'
                        : '#E0643A';

                    return (
                      <g
                        key={bar.year}
                        className="cursor-pointer focus:outline-none"
                        tabIndex={0}
                        role="button"
                        aria-label={`Transición ${bar.fromYear} a ${bar.year}: ${
                          val !== null ? formatSignedHa(val, 1) : 'sin dato'
                        }`}
                        onClick={() => onSelectYear(bar.year)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onSelectYear(bar.year);
                          }
                        }}
                        onMouseEnter={() => setHoveredDeltaYear(bar.year)}
                        onMouseLeave={() => setHoveredDeltaYear(null)}
                        onFocus={() => setHoveredDeltaYear(bar.year)}
                        onBlur={() => setHoveredDeltaYear(null)}
                      >
                        {/* Full-column hover highlight & generous hit area */}
                        <rect
                          x={slotX + 2}
                          y={deltaSvg.padTop}
                          width={Math.max(8, deltaSvg.slotW - 4)}
                          height={deltaSvg.plotH}
                          rx={6}
                          fill={isSelected ? '#D9D1B8' : isHovered ? '#D9D1B8' : 'transparent'}
                          fillOpacity={isSelected ? 0.55 : isHovered ? 0.35 : 0}
                        />

                        {val !== null ? (
                          <>
                            <rect
                              x={barX}
                              y={barY}
                              width={deltaSvg.barW}
                              height={magH}
                              rx={isFlatZero ? 1 : 4}
                              fill={barColor}
                              stroke={isSelected && !isFlatZero ? '#A3C962' : 'none'}
                              strokeWidth={isSelected && !isFlatZero ? 1.8 : 0}
                            />
                            {(isPeakPos || isPeakNeg || isSelected || isHovered) && (
                              <text
                                x={slotX + deltaSvg.slotW / 2}
                                y={isPos ? barY - 6 : barY + magH + 13}
                                textAnchor="middle"
                                className={`text-[10.5px] font-semibold tabular-nums ${
                                  isFlatZero
                                    ? 'fill-[#6B8B78]'
                                    : isPos
                                    ? 'fill-[#355044]'
                                    : 'fill-[#B8431D]'
                                }`}
                              >
                                {isFlatZero ? '0' : formatAxisHa(val, true)}
                              </text>
                            )}
                          </>
                        ) : (
                          <line
                            x1={barX}
                            y1={deltaSvg.zeroY}
                            x2={barX + deltaSvg.barW}
                            y2={deltaSvg.zeroY}
                            stroke="#6B8B78"
                            strokeWidth={2}
                            strokeDasharray="2 2"
                          />
                        )}

                        <text
                          x={slotX + deltaSvg.slotW / 2}
                          y={deltaSvg.height - 10}
                          textAnchor="middle"
                          className={`text-[11px] tabular-nums ${
                            isSelected
                              ? 'fill-[#1B2A24] font-bold'
                              : isHovered
                              ? 'fill-[#355044] font-semibold'
                              : 'fill-[#6B8B78]'
                          }`}
                        >
                          {bar.year}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>

              {/* Synchronized Inspector Footer */}
              {activeDeltaBar && (
                <div className="pt-3 border-t border-[#6B8B78]/20 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums">
                    <span className="font-semibold text-[#1B2A24]">
                      Intervalo {activeDeltaBar.fromYear} → {activeDeltaBar.year}
                    </span>
                    <span className="text-[#6B8B78]">
                      De{' '}
                      <strong className="text-[#1B2A24]">
                        {activeDeltaBar.prevVal !== null ? formatHa(activeDeltaBar.prevVal, 1) : 'Sin dato'}
                      </strong>{' '}
                      a{' '}
                      <strong className="text-[#1B2A24]">
                        {activeDeltaBar.currVal !== null ? formatHa(activeDeltaBar.currVal, 1) : 'Sin dato'}
                      </strong>
                    </span>
                    <span
                      className={`font-semibold ${
                        activeDeltaBar.deltaHa === null
                          ? 'text-[#6B8B78]'
                          : activeDeltaBar.deltaHa >= 0
                          ? 'text-[#355044]'
                          : 'text-[#E0643A]'
                      }`}
                    >
                      {activeDeltaBar.deltaHa !== null
                        ? `${formatSignedHa(activeDeltaBar.deltaHa, 1)}${
                            activeDeltaBar.deltaPct !== null
                              ? ` (${activeDeltaBar.deltaPct >= 0 ? '+' : ''}${activeDeltaBar.deltaPct.toFixed(2)}%)`
                              : ''
                          }`
                        : 'Sin dato'}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => onOpenYearOnMap(activeDeltaBar.year, 'land_cover')}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#355044] hover:text-[#E0643A] transition-colors shrink-0 self-start sm:self-auto"
                  >
                    <span>Ver corte {activeDeltaBar.year} en el mapa</span>
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
          </section>
        )}

        {/* 3. Asymmetric Secondary Row: Annual Surface Histogram (8 cols) + Synchronized Table (4 cols) */}
        {isAnnualReady && (
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left 8 Columns: Annual Stock Histogram (base 0 ha) */}
            <div className="lg:col-span-8 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2.5">
                <div className="space-y-0.5">
                  <h2 className="font-['Outfit',sans-serif] text-base sm:text-lg font-medium text-[#1B2A24]">
                    Histograma de superficie anual ({safeFrom}–{safeTo})
                  </h2>
                  <p className="text-xs text-[#6B8B78]">
                    Escala desde cero para comparar magnitudes reales año a año (MapBiomas Col. 1.0).
                  </p>
                </div>

                <div className="inline-flex items-center gap-1 bg-[#D9D1B8] p-1 rounded-full text-[11px] font-semibold self-start">
                  {(
                    [
                      { id: 'forest_split', label: 'Nativo + plantación' },
                      { id: 'territorial_share', label: 'Forestal vs otros' },
                      { id: 'selected_metric', label: 'Serie elegida' },
                    ] as const
                  ).map((mode) => (
                    <button
                      key={mode.id}
                      type="button"
                      aria-pressed={compositionMode === mode.id}
                      onClick={() => setCompositionMode(mode.id)}
                      className={`px-2.5 py-1 rounded-full transition-colors ${
                        compositionMode === mode.id
                          ? 'bg-[#355044] text-[#F4F1EA]'
                          : 'text-[#1B2A24] hover:bg-[#B9C8B2]/60'
                      }`}
                    >
                      {mode.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="rounded-3xl bg-[#EAE4D3]/75 border border-[#6B8B78]/20 p-4 space-y-3">
                {/* Legend for composition mode */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <div className="flex flex-wrap items-center gap-3.5">
                    {compositionMode === 'selected_metric' ? (
                      <span className="inline-flex items-center gap-1.5 font-medium text-[#1B2A24]">
                        <span
                          className="w-2.5 h-2.5 rounded-sm"
                          style={{ backgroundColor: metricMeta.color }}
                        />
                        <span>{metricMeta.label}</span>
                      </span>
                    ) : (
                      <>
                        <span className="inline-flex items-center gap-1.5 font-medium text-[#1B2A24]">
                          <span className="w-2.5 h-2.5 rounded-sm bg-[#355044]" />
                          <span>Bosque nativo (88, 89, 3)</span>
                        </span>
                        <span className="inline-flex items-center gap-1.5 font-medium text-[#1B2A24]">
                          <span className="w-2.5 h-2.5 rounded-sm bg-[#A3C962]" />
                          <span>Plantación forestal (9)</span>
                        </span>
                        {compositionMode === 'territorial_share' && (
                          <span className="inline-flex items-center gap-1.5 text-[#6B8B78]">
                            <span className="w-2.5 h-2.5 rounded-sm bg-[#D9D1B8] border border-[#6B8B78]/40" />
                            <span>Otros usos válidos</span>
                          </span>
                        )}
                      </>
                    )}
                  </div>
                  {stockSvg.avgHa !== null && (
                    <span className="text-[#6B8B78] tabular-nums">
                      Media: <strong className="text-[#1B2A24]">{formatHa(stockSvg.avgHa, 0)}</strong>
                    </span>
                  )}
                </div>

                <div className="w-full overflow-x-auto pb-1">
                  <svg
                    viewBox={`0 0 ${stockSvg.width} ${stockSvg.height}`}
                    className="w-full min-w-[460px] h-auto max-h-[256px] overflow-visible select-none"
                    role="img"
                    aria-label={`Histograma de superficie anual en hectáreas de ${safeFrom} a ${safeTo}`}
                  >
                  {[0, 0.5, 1].map((ratio) => {
                    const yVal = ratio * stockSvg.maxHa;
                    const yPos = stockSvg.padTop + stockSvg.plotH - ratio * stockSvg.plotH;
                    return (
                      <g key={ratio}>
                        <line
                          x1={stockSvg.padLeft}
                          y1={yPos}
                          x2={stockSvg.width - stockSvg.padRight}
                          y2={yPos}
                          stroke="#6B8B78"
                          strokeOpacity={ratio === 0 ? 0.45 : 0.2}
                          strokeDasharray={ratio === 0 ? undefined : '3 3'}
                        />
                        <text
                          x={stockSvg.padLeft - 7}
                          y={yPos + 3.5}
                          textAnchor="end"
                          className="fill-[#6B8B78] text-[10px] tabular-nums"
                        >
                          {formatAxisHa(yVal)}
                        </text>
                      </g>
                    );
                  })}

                  {/* Period Mean Reference Line */}
                  {stockSvg.avgHa !== null && (
                    <line
                      x1={stockSvg.padLeft}
                      y1={stockSvg.padTop + stockSvg.plotH - (stockSvg.avgHa / stockSvg.maxHa) * stockSvg.plotH}
                      x2={stockSvg.width - stockSvg.padRight}
                      y2={stockSvg.padTop + stockSvg.plotH - (stockSvg.avgHa / stockSvg.maxHa) * stockSvg.plotH}
                      stroke="#E0643A"
                      strokeOpacity={0.65}
                      strokeWidth={1.25}
                      strokeDasharray="4 4"
                    />
                  )}

                  {annualPoints.map((pt, idx) => {
                    const slotX = stockSvg.padLeft + idx * stockSvg.slotW;
                    const barX = slotX + (stockSvg.slotW - stockSvg.barW) / 2;
                    const baseY = stockSvg.padTop + stockSvg.plotH;
                    const isSelected = pt.year === effectiveSelectedYear;
                    const isHovered = pt.year === hoveredStockYear;
                    const showTick = annualPoints.length <= 10 || idx % 2 === 0 || idx === annualPoints.length - 1;

                    const nativeH =
                      pt.nativeForestHa !== null ? (pt.nativeForestHa / stockSvg.maxHa) * stockSvg.plotH : 0;
                    const plantH =
                      pt.plantationForestHa !== null ? (pt.plantationForestHa / stockSvg.maxHa) * stockSvg.plotH : 0;
                    const otherH =
                      pt.nonForestValidHa !== null ? (pt.nonForestValidHa / stockSvg.maxHa) * stockSvg.plotH : 0;
                    const selectedH =
                      pt.valueHa !== null ? (pt.valueHa / stockSvg.maxHa) * stockSvg.plotH : 0;

                    return (
                      <g
                        key={pt.year}
                        className="cursor-pointer focus:outline-none"
                        tabIndex={0}
                        role="button"
                        aria-label={`Año ${pt.year}: ${
                          pt.forestApprovedHa !== null ? formatHa(pt.forestApprovedHa, 1) : 'sin dato'
                        }`}
                        onClick={() => onSelectYear(pt.year)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onSelectYear(pt.year);
                          }
                        }}
                        onMouseEnter={() => setHoveredStockYear(pt.year)}
                        onMouseLeave={() => setHoveredStockYear(null)}
                        onFocus={() => setHoveredStockYear(pt.year)}
                        onBlur={() => setHoveredStockYear(null)}
                      >
                        <rect
                          x={slotX + 1}
                          y={stockSvg.padTop}
                          width={Math.max(6, stockSvg.slotW - 2)}
                          height={stockSvg.plotH}
                          rx={5}
                          fill={isSelected ? '#D9D1B8' : isHovered ? '#D9D1B8' : 'transparent'}
                          fillOpacity={isSelected ? 0.55 : isHovered ? 0.3 : 0}
                        />

                        {compositionMode === 'selected_metric' ? (
                          pt.valueHa !== null && (
                            <rect
                              x={barX}
                              y={baseY - Math.max(2, selectedH)}
                              width={stockSvg.barW}
                              height={Math.max(2, selectedH)}
                              rx={3}
                              fill={isSelected ? '#1B2A24' : metricMeta.color}
                            />
                          )
                        ) : (
                          pt.forestApprovedHa !== null && (
                            <>
                              {compositionMode === 'territorial_share' && otherH > 0 && (
                                <rect
                                  x={barX}
                                  y={baseY - nativeH - plantH - otherH}
                                  width={stockSvg.barW}
                                  height={otherH}
                                  rx={3}
                                  fill="#D9D1B8"
                                  stroke="#6B8B78"
                                  strokeOpacity={0.35}
                                  strokeWidth={0.7}
                                />
                              )}
                              {plantH > 0 && (
                                <rect
                                  x={barX}
                                  y={baseY - nativeH - plantH}
                                  width={stockSvg.barW}
                                  height={Math.max(1.5, plantH)}
                                  rx={compositionMode === 'forest_split' ? 3 : 0}
                                  fill="#A3C962"
                                />
                              )}
                              {nativeH > 0 && (
                                <rect
                                  x={barX}
                                  y={baseY - nativeH}
                                  width={stockSvg.barW}
                                  height={Math.max(2, nativeH)}
                                  rx={plantH <= 0 && compositionMode === 'forest_split' ? 3 : 0}
                                  fill={isSelected ? '#1B2A24' : '#355044'}
                                />
                              )}
                            </>
                          )
                        )}

                        {showTick && (
                          <text
                            x={slotX + stockSvg.slotW / 2}
                            y={stockSvg.height - 9}
                            textAnchor="middle"
                            className={`text-[10px] tabular-nums ${
                              isSelected ? 'fill-[#E0643A] font-bold' : 'fill-[#6B8B78]'
                            }`}
                          >
                            {pt.year}
                          </text>
                        )}
                      </g>
                    );
                  })}
                  </svg>
                </div>

                {activeStockPoint && (
                  <div className="pt-2.5 border-t border-[#6B8B78]/20 flex flex-wrap items-center justify-between gap-2 text-xs tabular-nums">
                    <span className="font-semibold text-[#1B2A24]">Corte {activeStockPoint.year}</span>
                    {compositionMode === 'selected_metric' ? (
                      <span className="text-[11px] text-[#6B8B78]">
                        {metricMeta.shortLabel}:{' '}
                        <strong className="text-[#1B2A24]">
                          {activeStockPoint.valueHa !== null ? formatHa(activeStockPoint.valueHa, 1) : '—'}
                        </strong>
                      </span>
                    ) : (
                      <div className="flex flex-wrap items-center gap-3 text-[11px]">
                        <span className="text-[#355044] font-semibold">
                          Nativo:{' '}
                          {activeStockPoint.nativeForestHa !== null ? formatHa(activeStockPoint.nativeForestHa, 1) : '—'}
                        </span>
                        <span className="text-[#6B8B78]">
                          Plantación:{' '}
                          <strong className="text-[#1B2A24]">
                            {activeStockPoint.plantationForestHa !== null
                              ? formatHa(activeStockPoint.plantationForestHa, 1)
                              : '—'}
                          </strong>
                        </span>
                        <span className="text-[#6B8B78]">
                          Total aprobado:{' '}
                          <strong className="text-[#1B2A24]">
                            {activeStockPoint.forestApprovedHa !== null
                              ? formatHa(activeStockPoint.forestApprovedHa, 1)
                              : '—'}
                          </strong>
                        </span>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Right 4 Columns: Synchronized Annual Ledger */}
            <div className="lg:col-span-4 space-y-3">
              <div className="flex items-end justify-between gap-2">
                <div>
                  <h2 className="font-['Outfit',sans-serif] text-base sm:text-lg font-medium text-[#1B2A24]">
                    Serie anual detallada
                  </h2>
                  <p className="text-xs text-[#6B8B78]">{metricMeta.shortLabel}</p>
                </div>
                <span className="text-[11px] font-semibold bg-[#D9D1B8] text-[#355044] px-2.5 py-0.5 rounded-full tabular-nums">
                  {annualPoints.length} años
                </span>
              </div>

              <div className="rounded-2xl border border-[#6B8B78]/20 bg-[#EAE4D3]/80 overflow-hidden">
                <div className="max-h-[332px] overflow-y-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead className="sticky top-0 bg-[#D9D1B8] text-[#1B2A24] text-[11px] z-10">
                      <tr>
                        <th className="py-2 px-3 font-semibold">Año</th>
                        <th className="py-2 px-3 font-semibold text-right">Superficie (ha)</th>
                        <th className="py-2 px-3 font-semibold text-right">Avance / det.</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#6B8B78]/15">
                      {annualPoints.map((pt, idx) => {
                        const prev = idx > 0 ? annualPoints[idx - 1].valueHa : null;
                        const delta =
                          pt.valueHa !== null && prev !== null ? pt.valueHa - prev : null;
                        const isActive = pt.year === effectiveSelectedYear;

                        return (
                          <tr
                            key={pt.year}
                            onClick={() => onSelectYear(pt.year)}
                            className={`cursor-pointer transition-colors ${
                              isActive
                                ? 'bg-[#355044] text-[#F4F1EA] font-semibold'
                                : 'hover:bg-[#D9D1B8]/65 text-[#1B2A24]'
                            }`}
                          >
                            <td className="py-2 px-3 tabular-nums">{pt.year}</td>
                            <td className="py-2 px-3 text-right tabular-nums">
                              {pt.valueHa !== null
                                ? pt.valueHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })
                                : 'Sin dato'}
                            </td>
                            <td
                              className={`py-2 px-3 text-right tabular-nums text-[11px] font-medium ${
                                isActive
                                  ? delta !== null && delta < 0
                                    ? 'text-[#F9DFD5]'
                                    : 'text-[#A3C962]'
                                  : delta === null
                                  ? 'text-[#6B8B78]'
                                  : delta > 0
                                  ? 'text-[#355044]'
                                  : delta < 0
                                  ? 'text-[#E0643A]'
                                  : 'text-[#6B8B78]'
                              }`}
                            >
                              {delta === null
                                ? 'Base'
                                : `${delta >= 0 ? '+' : ''}${delta.toLocaleString('es-MX', {
                                    maximumFractionDigits: 1,
                                  })}`}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* 4. Independent Hansen GFC v1.13 Gross Tree Cover Loss Histogram (Strict RN-05 / RN-06 Separation) */}
        <section className="pt-8 border-t border-[#6B8B78]/25 space-y-4">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2 text-xs text-[#E0643A] font-semibold">
                <span>Indicador satelital independiente · Umbral de copa ≥ {lossStats?.canopy_threshold_pct || 30}%</span>
              </div>
              <h2 className="font-['Outfit',sans-serif] text-lg sm:text-xl font-medium text-[#1B2A24]">
                Histograma de pérdida bruta anual de cobertura arbórea ({safeFrom}–{safeTo})
              </h2>
              <p className="text-xs text-[#6B8B78]">
                Serie anual de eventos de perturbación de dosel (Hansen / UMD / GLAD v1.13, píxel 30 m). Se presenta en escala separada respecto a MapBiomas.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onOpenYearOnMap(selectedYear, 'tree_cover_loss')}
              className="inline-flex items-center gap-1.5 rounded-full bg-[#F9DFD5] hover:bg-[#E0643A] text-[#B8431D] hover:text-white px-3.5 py-1.5 text-xs font-semibold transition-colors self-start md:self-auto shrink-0"
            >
              <span>Ver capa Hansen en el mapa</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Mandatory Scientific Disclaimer Banner (RN-05, RN-06) */}
          <div className="rounded-2xl bg-[#F9DFD5]/75 border border-[#E0643A]/30 px-4 py-3 text-xs text-[#1B2A24] flex items-start gap-2.5">
            <ShieldAlert className="w-4 h-4 text-[#E0643A] shrink-0 mt-0.5" />
            <p className="leading-relaxed">
              <strong className="text-[#B8431D]">Aviso científico obligatorio (Hansen GFC v1.13):</strong>{' '}
              {lossStats?.scientific_disclaimer ||
                'La pérdida bruta de cobertura arbórea (Hansen) mide perturbaciones del dosel arbóreo y NO equivale automáticamente a deforestación permanente ni cambio de uso de suelo.'}{' '}
              Estas cifras son independientes y no se suman ni restan con el stock anual de MapBiomas.
            </p>
          </div>

          {isLossUnavailable ? (
            <div className="rounded-2xl bg-[#F9DFD5]/70 border border-[#E0643A]/30 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-2.5">
                <AlertTriangle className="w-4 h-4 text-[#E0643A] shrink-0" />
                <span>Servicio de pérdida arbórea (Hansen GFC) no disponible temporalmente.</span>
              </div>
              <button
                type="button"
                onClick={onRetryStats}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#E0643A] text-white font-semibold shrink-0"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Reintentar consulta</span>
              </button>
            </div>
          ) : !isLossReady ? (
            <div className="rounded-2xl bg-[#EAE4D3] border border-[#6B8B78]/20 p-4 flex items-center gap-3 text-xs text-[#6B8B78]">
              <Clock className="w-4 h-4 text-[#E0643A] shrink-0" />
              <span>
                La serie anual de pérdida bruta (Hansen GFC v1.13) para {regionName} se encuentra pendiente de ingesta.
              </span>
            </div>
          ) : (
            <div className="rounded-3xl bg-[#EAE4D3]/75 border border-[#6B8B78]/20 p-4 sm:p-5 space-y-4">
              {/* Open-air 3-column Hansen Metrics */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pb-4 border-b border-[#6B8B78]/20 sm:divide-x sm:divide-[#6B8B78]/20">
                <div>
                  <span className="text-[11px] text-[#6B8B78] block">
                    Acumulado bruto ({safeFrom}–{safeTo})
                  </span>
                  <strong className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#E0643A] tabular-nums">
                    {formatHa(lossSummary.totalHa, 1)}
                  </strong>
                </div>
                <div className="sm:pl-4">
                  <span className="text-[11px] text-[#6B8B78] block">Año de mayor perturbación</span>
                  <strong className="font-['Outfit',sans-serif] text-xl sm:text-2xl font-light text-[#1B2A24] tabular-nums">
                    {lossSummary.peak
                      ? `${lossSummary.peak.year} · ${formatHa(lossSummary.peak.lossHa, 1)}`
                      : 'Sin eventos'}
                  </strong>
                </div>
                <div className="sm:pl-4">
                  <span className="text-[11px] text-[#6B8B78] block">Promedio anual del periodo</span>
                  <strong className="font-['Outfit',sans-serif] text-xl sm:text-2xl font-light text-[#355044] tabular-nums">
                    {lossSummary.avgHa !== null ? `${formatHa(lossSummary.avgHa, 1)} / año` : '—'}
                  </strong>
                </div>
              </div>

              {/* Epoch Legend */}
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <div className="flex flex-wrap items-center gap-3">
                  {[
                    { label: 'Pérdida temprana (2010–2014)', color: '#f59e0b' },
                    { label: 'Pérdida intermedia (2015–2019)', color: '#ea580c' },
                    { label: 'Pérdida reciente (2020–2025)', color: '#dc2626' },
                  ].map((ep) => (
                    <span key={ep.label} className="inline-flex items-center gap-1.5 text-[#1B2A24]">
                      <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: ep.color }} />
                      <span>{ep.label}</span>
                    </span>
                  ))}
                </div>
                <span className="text-[#6B8B78] font-medium">UMD / GLAD v1.13 · CC BY 4.0</span>
              </div>

              {/* Hansen Annual Histogram SVG */}
              <div className="w-full overflow-x-auto pb-1">
                <svg
                  viewBox="0 0 780 220"
                  className="w-full min-w-[540px] h-auto max-h-[240px] overflow-visible select-none"
                  role="img"
                  aria-label={`Histograma anual de pérdida bruta de cobertura arbórea Hansen de ${safeFrom} a ${safeTo}`}
                >
                  {[0, 0.5, 1].map((ratio) => {
                    const yVal = ratio * lossSummary.maxHa;
                    const yPos = 18 + 164 - ratio * 164;
                    return (
                      <g key={ratio}>
                        <line
                          x1={60}
                          y1={yPos}
                          x2={764}
                          y2={yPos}
                          stroke="#6B8B78"
                          strokeOpacity={ratio === 0 ? 0.45 : 0.2}
                          strokeDasharray={ratio === 0 ? undefined : '3 3'}
                        />
                        <text
                          x={52}
                          y={yPos + 4}
                          textAnchor="end"
                          className="fill-[#6B8B78] text-[11px] tabular-nums"
                        >
                          {formatAxisHa(yVal)}
                        </text>
                      </g>
                    );
                  })}

                  {lossSummary.avgHa !== null && (
                    <line
                      x1={60}
                      y1={18 + 164 - (lossSummary.avgHa / lossSummary.maxHa) * 164}
                      x2={764}
                      y2={18 + 164 - (lossSummary.avgHa / lossSummary.maxHa) * 164}
                      stroke="#355044"
                      strokeOpacity={0.65}
                      strokeWidth={1.25}
                      strokeDasharray="4 4"
                    />
                  )}

                  {lossPoints.map((pt, idx) => {
                    const plotW = 704;
                    const slotW = lossPoints.length > 0 ? plotW / lossPoints.length : plotW;
                    const barW = Math.min(34, Math.max(10, slotW * 0.62));
                    const slotX = 60 + idx * slotW;
                    const barX = slotX + (slotW - barW) / 2;
                    const val = pt.lossHa;
                    const isZeroLoss = val !== null && val <= 0;
                    const barH = val !== null && val > 0 ? Math.max(3, (val / lossSummary.maxHa) * 164) : 1.5;
                    const barY = 18 + 164 - barH;
                    const isSelected = pt.year === effectiveSelectedYear;
                    const isHovered = pt.year === hoveredLossYear;
                    const isPeak = lossSummary.peak?.year === pt.year && (val ?? 0) > 0;

                    return (
                      <g
                        key={pt.year}
                        className="cursor-pointer focus:outline-none"
                        tabIndex={0}
                        role="button"
                        aria-label={`Año ${pt.year}: ${
                          val !== null ? `${formatHa(val, 1)} de pérdida bruta` : 'sin dato'
                        }`}
                        onClick={() => onSelectYear(pt.year)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onSelectYear(pt.year);
                          }
                        }}
                        onMouseEnter={() => setHoveredLossYear(pt.year)}
                        onMouseLeave={() => setHoveredLossYear(null)}
                        onFocus={() => setHoveredLossYear(pt.year)}
                        onBlur={() => setHoveredLossYear(null)}
                      >
                        <rect
                          x={slotX + 2}
                          y={18}
                          width={Math.max(8, slotW - 4)}
                          height={164}
                          rx={6}
                          fill={isSelected ? '#D9D1B8' : isHovered ? '#D9D1B8' : 'transparent'}
                          fillOpacity={isSelected ? 0.55 : isHovered ? 0.3 : 0}
                        />
                        {val !== null && (
                          <>
                            <rect
                              x={barX}
                              y={barY}
                              width={barW}
                              height={barH}
                              rx={isZeroLoss ? 1 : 4}
                              fill={isZeroLoss ? '#B9C8B2' : isSelected ? '#1B2A24' : getHansenEpochColor(pt.year)}
                            />
                            {(isPeak || isSelected || isHovered) && (
                              <text
                                x={slotX + slotW / 2}
                                y={barY - 5}
                                textAnchor="middle"
                                className="fill-[#1B2A24] text-[10.5px] font-semibold tabular-nums"
                              >
                                {isZeroLoss ? '0' : formatAxisHa(val)}
                              </text>
                            )}
                          </>
                        )}
                        <text
                          x={slotX + slotW / 2}
                          y={205}
                          textAnchor="middle"
                          className={`text-[11px] tabular-nums ${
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

              {activeLossPoint && (
                <div className="pt-2.5 border-t border-[#6B8B78]/20 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs tabular-nums">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-semibold text-[#1B2A24]">Año {activeLossPoint.year}</span>
                    <span className="text-[#E0643A] font-semibold">
                      {activeLossPoint.lossHa !== null
                        ? `${formatHa(activeLossPoint.lossHa, 2)} de pérdida bruta de dosel`
                        : 'Sin dato'}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenYearOnMap(activeLossPoint.year, 'tree_cover_loss')}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#B8431D] hover:underline shrink-0 self-start sm:self-auto"
                  >
                    <span>Ver pérdida acumulada hasta {activeLossPoint.year} en el mapa</span>
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
          )}
        </section>

        {/* 5. Statewide Frequency Histogram: Distribution of Deterioration & Advance Across 125 Municipalities */}
        <section className="pt-8 border-t border-[#6B8B78]/25 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
            <div className="space-y-1">
              <h2 className="font-['Outfit',sans-serif] text-lg sm:text-xl font-medium text-[#1B2A24]">
                Distribución del cambio forestal en los 125 municipios ({safeFrom}→{safeTo})
              </h2>
              <p className="text-xs text-[#6B8B78]">
                Histograma de frecuencias según la variación neta de Cobertura Forestal Aprobada (MapBiomas Col. 1.0). Haz clic en una barra para listar los municipios de ese rango.
              </p>
            </div>
            {isMunicipalReady && (
              <div className="flex flex-wrap items-center gap-2 text-xs tabular-nums">
                <span className="px-2.5 py-1 rounded-full bg-[#F9DFD5] text-[#B8431D] font-semibold">
                  {municipalDistribution.lossCount} con deterioro
                </span>
                <span className="px-2.5 py-1 rounded-full bg-[#D9D1B8] text-[#1B2A24] font-semibold">
                  {municipalDistribution.stableCount} estables
                </span>
                <span className="px-2.5 py-1 rounded-full bg-[#B9C8B2]/80 text-[#1B2A24] font-semibold">
                  {municipalDistribution.gainCount} con avance
                </span>
              </div>
            )}
          </div>

          {isMunicipalUnavailable ? (
            <div className="rounded-2xl bg-[#F9DFD5]/70 border border-[#E0643A]/30 p-4 flex items-center justify-between gap-3 text-xs">
              <span>Distribución municipal no disponible temporalmente.</span>
              <button
                type="button"
                onClick={onRetryStats}
                className="px-3 py-1.5 rounded-full bg-[#E0643A] text-white font-semibold"
              >
                Reintentar
              </button>
            </div>
          ) : !isMunicipalReady ? (
            <div className="rounded-2xl bg-[#EAE4D3] border border-[#6B8B78]/20 p-4 text-xs text-[#6B8B78]">
              Cargando distribución estatal de cambios municipales para {safeFrom}→{safeTo}...
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Left 7 Columns: 7-Bin Frequency Histogram */}
              <div className="lg:col-span-7 rounded-3xl bg-[#EAE4D3]/75 border border-[#6B8B78]/20 p-4 sm:p-5 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#6B8B78]">
                    Eje vertical: <strong className="text-[#1B2A24]">número de municipios</strong> · Eje horizontal: cambio neto (ha)
                  </span>
                  {selectedBinId && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedBinId(null);
                        setRankingTab('deterioration');
                      }}
                      className="text-[11px] font-semibold text-[#E0643A] hover:underline"
                    >
                      Quitar filtro de rango
                    </button>
                  )}
                </div>

                <div className="w-full overflow-x-auto pb-1">
                  <svg
                    viewBox="0 0 600 228"
                    className="w-full min-w-[440px] h-auto max-h-[244px] overflow-visible select-none"
                    role="img"
                    aria-label={`Histograma de frecuencias de cambio forestal neto de los 125 municipios entre ${safeFrom} y ${safeTo}`}
                  >
                  {[0, 0.5, 1].map((ratio) => {
                    const yVal = Math.round(ratio * municipalDistribution.maxBinCount);
                    const yPos = 24 + 154 - ratio * 154;
                    return (
                      <g key={ratio}>
                        <line
                          x1={38}
                          y1={yPos}
                          x2={586}
                          y2={yPos}
                          stroke="#6B8B78"
                          strokeOpacity={ratio === 0 ? 0.45 : 0.2}
                          strokeDasharray={ratio === 0 ? undefined : '3 3'}
                        />
                        <text
                          x={30}
                          y={yPos + 3.5}
                          textAnchor="end"
                          className="fill-[#6B8B78] text-[10.5px] tabular-nums"
                        >
                          {yVal}
                        </text>
                      </g>
                    );
                  })}

                  {municipalDistribution.bins.map((bin, idx) => {
                    const plotW = 548;
                    const slotW = plotW / municipalDistribution.bins.length;
                    const barW = Math.min(54, slotW * 0.7);
                    const slotX = 38 + idx * slotW;
                    const barX = slotX + (slotW - barW) / 2;
                    const count = bin.items.length;
                    const barH = count > 0 ? Math.max(6, (count / municipalDistribution.maxBinCount) * 154) : 2;
                    const barY = 24 + 154 - barH;
                    const isSelectedBin = selectedBinId === bin.id;
                    const containsSelectedMuni = municipalDistribution.selectedMuniBinId === bin.id;

                    return (
                      <g
                        key={bin.id}
                        className="cursor-pointer focus:outline-none"
                        tabIndex={0}
                        role="button"
                        aria-label={`${bin.label}: ${count} municipios`}
                        onClick={() => handleSelectBin(bin.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            handleSelectBin(bin.id);
                          }
                        }}
                      >
                        <rect
                          x={barX}
                          y={barY}
                          width={barW}
                          height={barH}
                          rx={count > 0 ? 6 : 1}
                          fill={count > 0 ? bin.color : '#D9D1B8'}
                          fillOpacity={count > 0 ? 1 : 0.65}
                          stroke={isSelectedBin ? '#1B2A24' : containsSelectedMuni ? '#1B2A24' : 'none'}
                          strokeWidth={isSelectedBin ? 2.2 : containsSelectedMuni ? 1.5 : 0}
                          strokeDasharray={containsSelectedMuni && !isSelectedBin ? '3 2' : undefined}
                        />
                        <text
                          x={slotX + slotW / 2}
                          y={barY - 6}
                          textAnchor="middle"
                          className="fill-[#1B2A24] text-[11px] font-semibold tabular-nums"
                        >
                          {count}
                        </text>
                        <text
                          x={slotX + slotW / 2}
                          y={196}
                          textAnchor="middle"
                          className={`text-[10px] tabular-nums ${
                            isSelectedBin ? 'fill-[#1B2A24] font-bold' : 'fill-[#6B8B78]'
                          }`}
                        >
                          {bin.shortLabel}
                        </text>
                        {containsSelectedMuni && (
                          <text
                            x={slotX + slotW / 2}
                            y={212}
                            textAnchor="middle"
                            className="fill-[#355044] text-[9.5px] font-semibold"
                          >
                            Selección
                          </text>
                        )}
                      </g>
                    );
                  })}
                  </svg>
                </div>

                <p className="text-[11px] text-[#6B8B78] pt-1 border-t border-[#6B8B78]/15">
                  Criterio de estabilidad: variación neta entre -5 ha y +5 ha ({municipalDistribution.validCount} municipios clasificados
                  {municipalDistribution.nodataCount > 0 ? `, ${municipalDistribution.nodataCount} sin observación suficiente` : ''}).
                </p>
              </div>

              {/* Right 5 Columns: Municipal Deterioration / Advance Priority List */}
              <div className="lg:col-span-5 rounded-3xl bg-[#EAE4D3]/75 border border-[#6B8B78]/20 p-4 sm:p-5 space-y-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="inline-flex items-center gap-1 bg-[#D9D1B8] p-1 rounded-full text-[11px] font-semibold">
                    <button
                      type="button"
                      onClick={() => setRankingTab('deterioration')}
                      className={`px-2.5 py-1 rounded-full transition-colors ${
                        rankingTab === 'deterioration'
                          ? 'bg-[#E0643A] text-white'
                          : 'text-[#1B2A24] hover:bg-[#B9C8B2]/60'
                      }`}
                    >
                      Mayor deterioro
                    </button>
                    <button
                      type="button"
                      onClick={() => setRankingTab('advance')}
                      className={`px-2.5 py-1 rounded-full transition-colors ${
                        rankingTab === 'advance'
                          ? 'bg-[#355044] text-[#F4F1EA]'
                          : 'text-[#1B2A24] hover:bg-[#B9C8B2]/60'
                      }`}
                    >
                      Mayor avance
                    </button>
                    {activeBin && (
                      <button
                        type="button"
                        onClick={() => setRankingTab('bin')}
                        className={`px-2.5 py-1 rounded-full transition-colors inline-flex items-center gap-1 ${
                          rankingTab === 'bin'
                            ? 'bg-[#1B2A24] text-[#F4F1EA]'
                            : 'text-[#1B2A24] hover:bg-[#B9C8B2]/60'
                        }`}
                      >
                        <Filter className="w-3 h-3" />
                        <span>{activeBin.shortLabel}</span>
                      </button>
                    )}
                  </div>
                </div>

                {rankingTab === 'bin' && activeBin && (
                  <p className="text-[11px] text-[#6B8B78]">
                    Mostrando municipios en <strong className="text-[#1B2A24]">{activeBin.label}</strong> ({activeBin.items.length} total).
                  </p>
                )}

                {rankingItems.length === 0 ? (
                  <p className="text-xs text-[#6B8B78] py-4">
                    No hay municipios en esta categoría para el periodo {safeFrom}→{safeTo}.
                  </p>
                ) : (
                  <div className="divide-y divide-[#6B8B78]/15">
                    {rankingItems.map((item) => {
                      const delta = item.delta_forest_ha ?? 0;
                      const isCurrent = item.region_id === regionCode;
                      const barPct = Math.max(6, (Math.abs(delta) / maxRankingAbs) * 100);
                      const isNeg = delta < 0;

                      return (
                        <button
                          key={item.region_id}
                          type="button"
                          onClick={() => onSelectMunicipality(item.region_id)}
                          className={`w-full py-2.5 px-2 -mx-2 rounded-xl text-left transition-colors space-y-1.5 ${
                            isCurrent ? 'bg-[#D9D1B8]/80' : 'hover:bg-[#D9D1B8]/50'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="truncate font-semibold text-[#1B2A24]">
                              {item.name}{' '}
                              <span className="font-normal text-[#6B8B78] tabular-nums">({item.region_id})</span>
                            </span>
                            <span
                              className={`font-semibold tabular-nums shrink-0 ${
                                isNeg ? 'text-[#E0643A]' : 'text-[#355044]'
                              }`}
                            >
                              {formatSignedHa(delta, 1)}
                            </span>
                          </div>
                          <div className="h-1.5 w-full rounded-full bg-[#D9D1B8] overflow-hidden">
                            <div
                              className="h-full rounded-full"
                              style={{
                                width: `${barPct}%`,
                                backgroundColor: isNeg ? '#E0643A' : '#355044',
                              }}
                            />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}

                <p className="text-[11px] text-[#6B8B78] pt-1">
                  Haz clic en cualquier municipio para actualizar todos los histogramas con su serie histórica.
                </p>
              </div>
            </div>
          )}
        </section>

        {/* Footer Attribution & Methodology Action */}
        <footer className="pt-4 pb-6 border-t border-[#6B8B78]/20 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-[#6B8B78]">
          <span>
            Fuentes oficiales: MapBiomas México Col. 1.0 (CC BY 4.0) · Hansen / UMD / GLAD v1.13 (CC BY 4.0) · INEGI Marco Geoestadístico dic-2023.
          </span>
          <button
            type="button"
            onClick={onOpenMetadataModal}
            className="inline-flex items-center gap-1.5 font-semibold text-[#355044] hover:text-[#E0643A] transition-colors shrink-0 self-start sm:self-auto"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>Consultar metodología y citas completas</span>
          </button>
        </footer>
      </div>
    </div>
  );
};
