import React, { useMemo, useState } from 'react';
import {
  Layers,
  ChevronDown,
  ChevronUp,
  SlidersHorizontal,
  TrendingUp,
  BarChart3,
  X,
} from 'lucide-react';
import type {
  AnnualStatsResponse,
  FireLossStatsResponse,
  LossStatsResponse,
  TransitionStatsResponse,
  LegendClass,
} from '../types/forest';

export interface ResolvedLegendItem {
  code?: number | string;
  label: string;
  color: string;
}

interface InteractiveLegendProps {
  activeIndicator: 'land_cover' | 'tree_cover_loss' | 'fire_loss';
  selectedYear: number;
  onChangeYear?: (year: number) => void;
  isCompareMode: boolean;
  compareYearA: number;
  compareYearB: number;
  hasPixelTransitionRaster: boolean;
  changeDiffFilter: 'all' | 'loss' | 'gain';
  onChangeDiffFilter?: (filter: 'all' | 'loss' | 'gain') => void;
  resolvedLegendItems: ResolvedLegendItem[];
  legendClasses: LegendClass[];
  legendSourceBadge: string;
  annualStats: AnnualStatsResponse | null;
  lossStats: LossStatsResponse | null;
  fireLossStats?: FireLossStatsResponse | null;
  transitionStats: TransitionStatsResponse | null;
  selectedTerritoryName: string;
}

type LandCoverGroupFilter = 'all' | 'forest' | 'other';

interface EnrichedClassRow {
  code: number;
  label: string;
  color: string;
  areaHa: number;
  pct: number;
  deltaHa: number | null;
  isForestApproved: boolean;
  isNativeForest: boolean;
}

function getHansenEpochColor(year: number): string {
  if (year <= 2014) return '#f59e0b';
  if (year <= 2019) return '#ea580c';
  return '#dc2626';
}

function formatCompactHa(val: number): string {
  if (Math.abs(val) >= 100000) {
    return `${(val / 1000).toLocaleString('es-MX', { maximumFractionDigits: 1 })}k ha`;
  }
  return `${Math.round(val).toLocaleString('es-MX')} ha`;
}

export const InteractiveLegend: React.FC<InteractiveLegendProps> = ({
  activeIndicator,
  selectedYear,
  onChangeYear,
  isCompareMode,
  compareYearA,
  compareYearB,
  hasPixelTransitionRaster,
  changeDiffFilter,
  onChangeDiffFilter,
  resolvedLegendItems,
  legendClasses,
  legendSourceBadge,
  annualStats,
  lossStats,
  fireLossStats = null,
  transitionStats,
  selectedTerritoryName,
}) => {
  const [isDesktopOpen, setIsDesktopOpen] = useState<boolean>(true);
  const [isMobileOpen, setIsMobileOpen] = useState<boolean>(false);
  const [groupFilter, setGroupFilter] = useState<LandCoverGroupFilter>('all');
  const [hoveredCode, setHoveredCode] = useState<number | null>(null);
  const [inspectedCode, setInspectedCode] = useState<number | null>(null);
  const [showAllClasses, setShowAllClasses] = useState<boolean>(false);
  const [hoveredLossYear, setHoveredLossYear] = useState<number | null>(null);

  const fromYr = Math.min(compareYearA, compareYearB);
  const toYr = Math.max(compareYearA, compareYearB);
  const effectiveYear = isCompareMode ? toYr : selectedYear;

  const classMetaMap = useMemo(() => {
    const map = new Map<number, LegendClass>();
    for (const c of legendClasses) {
      map.set(c.code, c);
    }
    return map;
  }, [legendClasses]);

  // Build real proportional land-cover rows for effectiveYear (plus compare delta when in compare mode)
  const landCoverData = useMemo(() => {
    if (annualStats?.data_status !== 'ready' || !annualStats.series.length) {
      return null;
    }
    const targetSeries = annualStats.series.find((s) => s.year === effectiveYear);
    if (!targetSeries) return null;

    const baselineSeries = annualStats.series.find((s) => s.year === (isCompareMode ? fromYr : 2010));
    const baselineMap = new Map<number, number>();
    if (baselineSeries) {
      for (const c of baselineSeries.classes) {
        if (c.code !== 27) baselineMap.set(c.code, c.area_ha ?? 0);
      }
    }

    const validClasses = targetSeries.classes.filter(
      (c) => c.code !== 27 && c.area_ha !== null && c.area_ha !== undefined && c.area_ha > 0
    );
    const totalValidHa = validClasses.reduce((acc, c) => acc + (c.area_ha ?? 0), 0);
    if (totalValidHa <= 0) return null;

    const rows: EnrichedClassRow[] = validClasses
      .map((c) => {
        const meta = classMetaMap.get(c.code);
        const areaHa = c.area_ha ?? 0;
        const baseHa = baselineMap.get(c.code);
        const isForestApproved = c.is_forest_approved ?? meta?.is_forest_approved ?? false;
        const isNativeForest = c.is_native_forest ?? meta?.is_native_forest ?? (isForestApproved && c.code !== 9);
        return {
          code: c.code,
          label: c.name_es || meta?.name_es || `Clase ${c.code}`,
          color: c.hex_color || meta?.hex_color || '#64748b',
          areaHa,
          pct: (areaHa / totalValidHa) * 100,
          deltaHa: baseHa !== undefined ? areaHa - baseHa : null,
          isForestApproved,
          isNativeForest,
        };
      })
      .sort((a, b) => b.areaHa - a.areaHa);

    const forestHa = rows.filter((r) => r.isForestApproved).reduce((acc, r) => acc + r.areaHa, 0);
    const otherHa = Math.max(0, totalValidHa - forestHa);

    return {
      rows,
      totalValidHa,
      forestPct: (forestHa / totalValidHa) * 100,
      otherPct: (otherHa / totalValidHa) * 100,
    };
  }, [annualStats, effectiveYear, isCompareMode, fromYr, classMetaMap]);

  // Build 2010-2025 sparkline data for the currently inspected class
  const inspectedSparkline = useMemo(() => {
    if (inspectedCode === null || annualStats?.data_status !== 'ready') return null;
    const points = annualStats.series
      .map((s) => {
        const found = s.classes.find((c) => c.code === inspectedCode);
        return {
          year: s.year,
          areaHa: found?.area_ha ?? 0,
        };
      })
      .sort((a, b) => a.year - b.year);

    if (points.length < 2) return null;
    const values = points.map((p) => p.areaHa);
    const minVal = Math.min(...values);
    const maxVal = Math.max(...values);
    const range = Math.max(maxVal - minVal, 1);
    const first = points[0];
    const current = points.find((p) => p.year === effectiveYear) || points[points.length - 1];
    const deltaHa = current.areaHa - first.areaHa;
    const deltaPct = first.areaHa > 0 ? (deltaHa / first.areaHa) * 100 : null;

    return {
      points,
      minVal,
      maxVal,
      range,
      firstYear: first.year,
      currentYear: current.year,
      deltaHa,
      deltaPct,
    };
  }, [inspectedCode, annualStats, effectiveYear]);

  // Filter rows by active group tab
  const filteredRows = useMemo(() => {
    if (!landCoverData) return [];
    if (groupFilter === 'forest') return landCoverData.rows.filter((r) => r.isForestApproved);
    if (groupFilter === 'other') return landCoverData.rows.filter((r) => !r.isForestApproved);
    return landCoverData.rows;
  }, [landCoverData, groupFilter]);

  const maxRowHa = filteredRows.length > 0 ? filteredRows[0].areaHa : 1;
  const visibleRows = showAllClasses ? filteredRows : filteredRows.slice(0, 6);
  const hoveredRow = hoveredCode !== null ? landCoverData?.rows.find((r) => r.code === hoveredCode) || null : null;

  // Hansen / UMD Fire loss series for interactive temporal histogram (shared cleanly across both pixel-loss layers)
  const isFireLossIndicator = activeIndicator === 'fire_loss';
  const temporalLossSeries = useMemo(() => {
    if (isFireLossIndicator) {
      if (fireLossStats?.data_status !== 'ready') return [];
      return [...(fireLossStats.series || [])]
        .filter((s) => s.year >= 2010 && s.year <= 2025)
        .sort((a, b) => a.year - b.year)
        .map((s) => ({ year: s.year, ha: s.fire_loss_ha || 0 }));
    }
    if (activeIndicator !== 'tree_cover_loss' || lossStats?.data_status !== 'ready') return [];
    return [...(lossStats.series || [])]
      .filter((s) => s.year >= 2010 && s.year <= 2025)
      .sort((a, b) => a.year - b.year)
      .map((s) => ({ year: s.year, ha: s.gross_tree_cover_loss_ha || 0 }));
  }, [activeIndicator, isFireLossIndicator, fireLossStats, lossStats]);

  const maxTemporalLossHa = useMemo(() => {
    return Math.max(1, ...temporalLossSeries.map((s) => s.ha));
  }, [temporalLossSeries]);

  const hoveredLossEntry = hoveredLossYear !== null
    ? temporalLossSeries.find((s) => s.year === hoveredLossYear) || null
    : temporalLossSeries.find((s) => s.year === effectiveYear) || null;

  // Top real non-persistence transitions for change-diff mode
  const topTransitions = useMemo(() => {
    if (!hasPixelTransitionRaster || transitionStats?.data_status !== 'ready') return [];
    return (transitionStats.transitions || [])
      .filter((t): t is typeof t & { area_ha: number } => !t.is_persistence && t.area_ha != null && t.area_ha > 0)
      .sort((a, b) => b.area_ha - a.area_ha)
      .slice(0, 3);
  }, [hasPixelTransitionRaster, transitionStats]);

  const changedPct = useMemo(() => {
    if (
      transitionStats?.data_status !== 'ready' ||
      transitionStats.changed_area_ha == null ||
      transitionStats.unchanged_area_ha == null
    ) {
      return null;
    }
    const total = transitionStats.changed_area_ha + transitionStats.unchanged_area_ha;
    if (total <= 0) return null;
    return {
      changedHa: transitionStats.changed_area_ha,
      unchangedHa: transitionStats.unchanged_area_ha,
      changedPct: (transitionStats.changed_area_ha / total) * 100,
    };
  }, [transitionStats]);

  if (resolvedLegendItems.length === 0) return null;

  const headerTitle = hasPixelTransitionRaster
    ? `Cambios ${fromYr}→${toYr}`
    : activeIndicator === 'fire_loss'
    ? `Zonas incendiadas (${effectiveYear})`
    : activeIndicator === 'tree_cover_loss'
    ? `Pérdida arbórea (${effectiveYear})`
    : `Composición ${effectiveYear}`;

  // Normalize verbose transition labels into crisp, scannable Spanish captions
  const formatTransitionShortLabel = (label: string): string => {
    const lower = label.toLowerCase();
    if (lower.includes('pérdida') && lower.includes('bosque')) return 'Pérdida de bosque';
    if (lower.includes('recuperación')) return 'Recuperación forestal';
    if (lower.includes('plantación')) return 'Nueva plantación forestal';
    if (lower.includes('ganancia') && lower.includes('agua')) return 'Ganancia de agua';
    if (lower.includes('reducción') && lower.includes('agua')) return 'Reducción de agua';
    if (lower.includes('sin cambio')) return 'Terreno sin cambio (atenuado)';
    if (lower.includes('no-data') || lower.includes('sin observación')) return 'Sin observación (clase 27)';
    return label;
  };

  const renderLegendBody = () => {
    // MODE 1: High-Contrast Pixel Change Difference
    if (hasPixelTransitionRaster) {
      return (
        <div className="space-y-2.5">
          {/* Interactive Map Filter Cards (untruncated proportions) */}
          {onChangeDiffFilter && (
            <div className="grid grid-cols-[0.82fr_0.96fr_1.22fr] gap-1 bg-[#D9D1B8]/70 p-1 rounded-xl text-[11px] font-semibold">
              {(
                [
                  { id: 'all', label: 'Todos', dot: '#355044' },
                  { id: 'loss', label: 'Pérdida', dot: '#F59E0B' },
                  { id: 'gain', label: 'Recuperación', dot: '#00E5A0' },
                ] as const
              ).map((opt) => {
                const active = changeDiffFilter === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onChangeDiffFilter(opt.id)}
                    className={`py-1.5 px-1.5 rounded-lg flex items-center justify-center gap-1 transition-all whitespace-nowrap ${
                      active
                        ? 'bg-[#355044] text-[#F4F1EA] shadow-xs'
                        : 'text-[#1B2A24] hover:bg-[#D9D1B8]'
                    }`}
                  >
                    <span
                      className="w-2 h-2 rounded-full shrink-0 border border-black/15"
                      style={{ backgroundColor: opt.dot }}
                    />
                    <span>{opt.label}</span>
                  </button>
                );
              })}
            </div>
          )}

          {/* Proportional Modified vs Unchanged Bar */}
          {changedPct && (
            <div className="space-y-1">
              <div className="flex items-center justify-between text-[11px] tabular-nums">
                <span className="text-[#1B2A24] font-semibold">
                  Modificado: {changedPct.changedPct.toFixed(1)}% ({formatCompactHa(changedPct.changedHa)})
                </span>
                <span className="text-[#6B8B78]">
                  Estable: {(100 - changedPct.changedPct).toFixed(1)}%
                </span>
              </div>
              <div className="h-2.5 w-full rounded-full overflow-hidden bg-[#D9D1B8] flex">
                <div
                  className="h-full bg-[#F59E0B] transition-all duration-300"
                  style={{ width: `${Math.max(2, Math.min(100, changedPct.changedPct))}%` }}
                  title={`Superficie modificada: ${formatCompactHa(changedPct.changedHa)}`}
                />
                <div
                  className="h-full bg-[#6B8B78]/45 flex-1"
                  title={`Sin cambio: ${formatCompactHa(changedPct.unchangedHa)}`}
                />
              </div>
            </div>
          )}

          {/* Clickable Transition Swatches (clean single column, zero truncation) */}
          <div className="space-y-0.5 text-[11px]">
            {resolvedLegendItems.map((item, idx) => {
              const lower = item.label.toLowerCase();
              const targetFilter: 'all' | 'loss' | 'gain' | null =
                lower.includes('pérdida') || lower.includes('reducción')
                  ? 'loss'
                  : lower.includes('recuperación') || lower.includes('ganancia') || lower.includes('plantación')
                  ? 'gain'
                  : null;
              const isDimmed =
                targetFilter !== null && changeDiffFilter !== 'all' && changeDiffFilter !== targetFilter;
              const isFilterable = targetFilter !== null && !!onChangeDiffFilter;
              const shortLabel = formatTransitionShortLabel(item.label);

              return (
                <button
                  key={item.code ?? `${item.label}-${idx}`}
                  type="button"
                  disabled={!isFilterable}
                  onClick={() => {
                    if (!onChangeDiffFilter || !targetFilter) return;
                    onChangeDiffFilter(changeDiffFilter === targetFilter ? 'all' : targetFilter);
                  }}
                  className={`w-full flex items-center justify-between gap-2 px-2 py-1 rounded-lg text-left transition-all border ${
                    isDimmed
                      ? 'opacity-40 border-transparent bg-transparent'
                      : targetFilter !== null && changeDiffFilter === targetFilter
                      ? 'bg-[#F4F1EA] border-[#355044]/40 font-semibold'
                      : 'border-transparent hover:bg-[#D9D1B8]/60'
                  } ${!isFilterable ? 'cursor-default' : 'cursor-pointer'}`}
                  title={isFilterable ? `${item.label} (clic para filtrar en el mapa)` : item.label}
                >
                  <span className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0 border border-[#1B2A24]/15"
                      style={{ backgroundColor: item.color }}
                    />
                    <span className="truncate">{shortLabel}</span>
                  </span>
                  {isFilterable && (
                    <span className="text-[9.5px] text-[#6B8B78] shrink-0">
                      {changeDiffFilter === targetFilter ? 'Activo' : 'Filtrar'}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {/* Top Real Transitions Mini-Bars */}
          {topTransitions.length > 0 && (
            <div className="pt-2 border-t border-[#6B8B78]/20 space-y-1.5">
              <span className="text-[10px] font-semibold text-[#6B8B78] uppercase tracking-wider block">
                Principales flujos · {selectedTerritoryName}
              </span>
              {topTransitions.map((t, i) => {
                const pctOfMax = Math.max(8, (t.area_ha / topTransitions[0].area_ha) * 100);
                return (
                  <div key={`${t.class_from}-${t.class_to}-${i}`} className="space-y-0.5 text-[11px]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1 min-w-0 truncate text-[#1B2A24]">
                        <span
                          className="w-2 h-2 rounded-full shrink-0"
                          style={{ backgroundColor: t.hex_from || '#355044' }}
                        />
                        <span className="truncate">{t.name_from}</span>
                        <span className="text-[#6B8B78]">→</span>
                        <span
                          className="w-2 h-2 rounded-full shrink-0"
                          style={{ backgroundColor: t.hex_to || '#F59E0B' }}
                        />
                        <span className="truncate">{t.name_to}</span>
                      </span>
                      <span className="font-semibold tabular-nums text-[#355044] shrink-0">
                        {formatCompactHa(t.area_ha)}
                      </span>
                    </div>
                    <div className="h-1 w-full rounded-full bg-[#D9D1B8]/80 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[#355044]/75"
                        style={{ width: `${pctOfMax}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      );
    }

    // MODE 2: Hansen / UMD Fire Loss Interactive Temporal Histogram
    if (activeIndicator === 'tree_cover_loss' || activeIndicator === 'fire_loss') {
      return (
        <div className="space-y-2.5">
          {temporalLossSeries.length > 0 && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-[#6B8B78] font-medium flex items-center gap-1">
                  <BarChart3 className="w-3 h-3 text-[#E0643A]" />
                  <span>Clic en barra para saltar de año</span>
                </span>
                {hoveredLossEntry && (
                  <span className="font-semibold text-[#1B2A24] tabular-nums">
                    {hoveredLossEntry.year}:{' '}
                    {hoveredLossEntry.ha.toLocaleString('es-MX', {
                      maximumFractionDigits: 1,
                    })}{' '}
                    ha
                  </span>
                )}
              </div>

              <div
                className="h-20 flex items-end gap-1 px-2 pt-2 pb-1 rounded-xl bg-[#F4F1EA]/90 border border-[#6B8B78]/15"
                onMouseLeave={() => setHoveredLossYear(null)}
              >
                {temporalLossSeries.map((pt) => {
                  const val = pt.ha;
                  const heightPct = val > 0 ? Math.max(8, (val / maxTemporalLossHa) * 100) : 3;
                  const isActiveYear = pt.year === effectiveYear;
                  const isWithinCutoff = pt.year <= effectiveYear;
                  return (
                    <button
                      key={pt.year}
                      type="button"
                      onMouseEnter={() => setHoveredLossYear(pt.year)}
                      onFocus={() => setHoveredLossYear(pt.year)}
                      onClick={() => onChangeYear?.(pt.year)}
                      aria-label={`Año ${pt.year}: ${val.toFixed(1)} hectáreas`}
                      title={`${pt.year}: ${val.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha (clic para ver corte)`}
                      className="flex-1 h-full flex flex-col justify-end items-center group focus:outline-none"
                    >
                      <span
                        className={`w-full rounded-t-sm transition-all ${
                          isActiveYear
                            ? 'ring-2 ring-[#1B2A24] ring-offset-1 ring-offset-[#F4F1EA]'
                            : 'group-hover:brightness-110'
                        }`}
                        style={{
                          height: `${heightPct}%`,
                          backgroundColor: getHansenEpochColor(pt.year),
                          opacity: isWithinCutoff ? 1 : 0.25,
                        }}
                      />
                    </button>
                  );
                })}
              </div>
              <div className="flex items-center justify-between text-[10px] text-[#6B8B78] tabular-nums px-1">
                <span>2010</span>
                <span>Corte activo: ≤ {effectiveYear}</span>
                <span>2025</span>
              </div>
            </div>
          )}

          {/* Epoch Color Key */}
          <div className="grid grid-cols-3 gap-1.5 text-[10px]">
            {[
              { label: '2010–2014', color: '#f59e0b' },
              { label: '2015–2019', color: '#ea580c' },
              { label: '2020–2025', color: '#dc2626' },
            ].map((ep) => (
              <div
                key={ep.label}
                className="flex items-center gap-1.5 bg-[#F4F1EA]/70 px-2 py-1 rounded-lg border border-[#6B8B78]/15"
              >
                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: ep.color }} />
                <span className="font-medium tabular-nums">{ep.label}</span>
              </div>
            ))}
          </div>

          <p className="pt-1.5 border-t border-[#6B8B78]/15 text-[10px] leading-snug text-[#6B8B78]">
            {isFireLossIndicator
              ? 'Píxeles exactos a 30 m con pérdida de dosel (>= 30%) cuyo agente directo fue incendio forestal (UMD/GLAD v1.13, Tyukavina et al., 2022).'
              : 'Umbral de dosel ≥ 30%. Mide pérdida bruta de cobertura arbórea y no equivale automáticamente a deforestación permanente ni cambio de uso del suelo (RN-05 / RN-06).'}
          </p>
        </div>
      );
    }

    // MODE 3: MapBiomas Land Cover Interactive Proportional Visualizer
    if (!landCoverData) {
      // Graceful compact fallback while stats load
      const fallbackItems = showAllClasses ? resolvedLegendItems : resolvedLegendItems.slice(0, 8);
      return (
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-x-2.5 gap-y-1.5 text-[11px] max-h-44 overflow-y-auto pr-1">
            {fallbackItems.map((item, idx) => (
              <div key={item.code ?? `${item.label}-${idx}`} className="flex items-center gap-1.5 min-w-0">
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0 border border-[#1B2A24]/15"
                  style={{ backgroundColor: item.color }}
                />
                <span className="truncate">{item.label}</span>
              </div>
            ))}
          </div>
          {resolvedLegendItems.length > 8 && (
            <button
              type="button"
              onClick={() => setShowAllClasses((p) => !p)}
              className="w-full pt-1.5 border-t border-[#6B8B78]/15 text-[11px] font-semibold text-[#355044] hover:text-[#E0643A]"
            >
              {showAllClasses ? 'Mostrar resumen' : `Ver las ${resolvedLegendItems.length} categorías`}
            </button>
          )}
        </div>
      );
    }

    return (
      <div className="space-y-2.5">
        {/* Stacked Proportional Composition Bar with Linked Brushing */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[11px] min-h-[16px] gap-2">
            {hoveredRow ? (
              <>
                <span className="font-semibold text-[#1B2A24] truncate flex items-center gap-1.5">
                  <span
                    className="w-2 h-2 rounded-full shrink-0"
                    style={{ backgroundColor: hoveredRow.color }}
                  />
                  <span className="truncate">{hoveredRow.label}</span>
                </span>
                <span className="font-semibold text-[#355044] tabular-nums shrink-0">
                  {hoveredRow.pct.toFixed(1)}% · {formatCompactHa(hoveredRow.areaHa)}
                </span>
              </>
            ) : (
              <>
                <span className="text-[#6B8B78] truncate">{selectedTerritoryName}</span>
                <span className="text-[#355044] font-semibold tabular-nums shrink-0">
                  Bosque {landCoverData.forestPct.toFixed(1)}%
                </span>
              </>
            )}
          </div>

          <div
            className="h-3.5 w-full rounded-full overflow-hidden bg-[#D9D1B8] flex gap-[1px] p-[1px]"
            onMouseLeave={() => setHoveredCode(null)}
          >
            {landCoverData.rows.map((row) => {
              const matchesGroup =
                groupFilter === 'all' ||
                (groupFilter === 'forest' && row.isForestApproved) ||
                (groupFilter === 'other' && !row.isForestApproved);
              const isHighlighted = hoveredCode === row.code || inspectedCode === row.code;
              const isDimmed =
                !matchesGroup || (hoveredCode !== null && hoveredCode !== row.code);

              return (
                <button
                  key={row.code}
                  type="button"
                  onMouseEnter={() => setHoveredCode(row.code)}
                  onFocus={() => setHoveredCode(row.code)}
                  onClick={() => setInspectedCode((prev) => (prev === row.code ? null : row.code))}
                  aria-label={`${row.label}: ${row.pct.toFixed(1)}% (${formatCompactHa(row.areaHa)})`}
                  title={`${row.label}: ${row.pct.toFixed(1)}% · ${formatCompactHa(row.areaHa)} (clic para ver serie)`}
                  className="h-full transition-all duration-150 first:rounded-l-full last:rounded-r-full focus:outline-none"
                  style={{
                    width: `${Math.max(1.2, row.pct)}%`,
                    backgroundColor: row.color,
                    opacity: isDimmed ? 0.25 : 1,
                    transform: isHighlighted ? 'scaleY(1.15)' : 'scaleY(1)',
                  }}
                />
              );
            })}
          </div>
        </div>

        {/* Group Filter Tabs */}
        <div className="grid grid-cols-3 gap-1 bg-[#D9D1B8]/70 p-0.5 rounded-xl text-[10px] font-semibold">
          {(
            [
              { id: 'all', label: `Todas (${landCoverData.rows.length})` },
              { id: 'forest', label: `Bosque ${landCoverData.forestPct.toFixed(0)}%` },
              { id: 'other', label: `Otros ${landCoverData.otherPct.toFixed(0)}%` },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              aria-pressed={groupFilter === tab.id}
              onClick={() => setGroupFilter(tab.id)}
              className={`py-1 px-1.5 rounded-lg transition-colors tabular-nums ${
                groupFilter === tab.id
                  ? 'bg-[#355044] text-[#F4F1EA] shadow-xs'
                  : 'text-[#1B2A24] hover:bg-[#D9D1B8]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Interactive Class Rows with Proportional Bars + Click-to-Inspect Sparkline */}
        <div
          className="space-y-1 max-h-52 overflow-y-auto pr-1"
          onMouseLeave={() => setHoveredCode(null)}
        >
          {visibleRows.map((row) => {
            const isHovered = hoveredCode === row.code;
            const isInspected = inspectedCode === row.code;
            const barWidthPct = Math.max(3, (row.areaHa / maxRowHa) * 100);

            return (
              <div
                key={row.code}
                className={`rounded-xl transition-colors border ${
                  isInspected
                    ? 'bg-[#F4F1EA] border-[#355044]/30 shadow-xs'
                    : isHovered
                    ? 'bg-[#F4F1EA]/70 border-[#6B8B78]/25'
                    : 'border-transparent hover:bg-[#F4F1EA]/60'
                }`}
              >
                <button
                  type="button"
                  aria-expanded={isInspected}
                  onMouseEnter={() => setHoveredCode(row.code)}
                  onFocus={() => setHoveredCode(row.code)}
                  onClick={() => setInspectedCode((prev) => (prev === row.code ? null : row.code))}
                  className="w-full px-2 py-1.5 text-left space-y-1 focus:outline-none"
                >
                  <div className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="flex items-center gap-1.5 min-w-0">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0 border border-[#1B2A24]/15"
                        style={{ backgroundColor: row.color }}
                      />
                      <span className="truncate font-medium text-[#1B2A24]">{row.label}</span>
                    </span>
                    <span className="flex items-center gap-1.5 shrink-0 tabular-nums">
                      {isCompareMode && row.deltaHa !== null && Math.abs(row.deltaHa) >= 0.5 && (
                        <span
                          className={`text-[10px] font-semibold ${
                            row.deltaHa >= 0 ? 'text-[#047857]' : 'text-[#B45309]'
                          }`}
                        >
                          {row.deltaHa >= 0 ? '+' : ''}
                          {Math.round(row.deltaHa).toLocaleString('es-MX')}
                        </span>
                      )}
                      <span className="font-semibold text-[#1B2A24]">{row.pct.toFixed(1)}%</span>
                      <span className="text-[10px] text-[#6B8B78]">{formatCompactHa(row.areaHa)}</span>
                    </span>
                  </div>

                  {/* Proportional Surface Bar */}
                  <div className="h-1 w-full rounded-full bg-[#D9D1B8]/70 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-200"
                      style={{
                        width: `${barWidthPct}%`,
                        backgroundColor: row.color,
                      }}
                    />
                  </div>
                </button>

                {/* Inline Interactive Sparkline Inspector on Click */}
                {isInspected && inspectedSparkline && (
                  <div className="px-2.5 pb-2.5 pt-1 border-t border-[#6B8B78]/15 space-y-1.5">
                    <div className="flex items-center justify-between text-[10px]">
                      <span className="text-[#6B8B78] font-medium">
                        {row.isForestApproved
                          ? row.isNativeForest
                            ? 'Bosque nativo aprobado'
                            : 'Plantación aprobada (no nativo)'
                          : 'Uso no forestal'}
                      </span>
                      <span
                        className={`font-semibold tabular-nums flex items-center gap-0.5 ${
                          inspectedSparkline.deltaHa >= 0 ? 'text-[#047857]' : 'text-[#B45309]'
                        }`}
                      >
                        <TrendingUp className="w-2.5 h-2.5" />
                        <span>
                          {inspectedSparkline.firstYear}→{inspectedSparkline.currentYear}:{' '}
                          {inspectedSparkline.deltaHa >= 0 ? '+' : ''}
                          {formatCompactHa(inspectedSparkline.deltaHa)}
                        </span>
                      </span>
                    </div>

                    {/* Clickable 2010-2025 Sparkline SVG */}
                    <div className="bg-[#EAE4D3]/60 rounded-lg p-1.5 border border-[#6B8B78]/15">
                      <svg
                        viewBox="0 0 260 44"
                        className="w-full h-11 overflow-visible"
                        role="img"
                        aria-label={`Serie histórica ${row.label} 2010 a 2025`}
                      >
                        <polyline
                          fill="none"
                          stroke={row.color}
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          points={inspectedSparkline.points
                            .map((pt, idx) => {
                              const x =
                                (idx / Math.max(1, inspectedSparkline.points.length - 1)) * 244 + 8;
                              const y =
                                36 -
                                ((pt.areaHa - inspectedSparkline.minVal) / inspectedSparkline.range) *
                                  28;
                              return `${x.toFixed(1)},${y.toFixed(1)}`;
                            })
                            .join(' ')}
                        />
                        {inspectedSparkline.points.map((pt, idx) => {
                          const x =
                            (idx / Math.max(1, inspectedSparkline.points.length - 1)) * 244 + 8;
                          const y =
                            36 -
                            ((pt.areaHa - inspectedSparkline.minVal) / inspectedSparkline.range) * 28;
                          const isCurrent = pt.year === effectiveYear;
                          return (
                            <g key={pt.year}>
                              <circle
                                cx={x}
                                cy={y}
                                r={isCurrent ? 4.5 : 2.5}
                                fill={isCurrent ? '#1B2A24' : row.color}
                                stroke="#F4F1EA"
                                strokeWidth={isCurrent ? 1.5 : 0.8}
                                className={onChangeYear && !isCompareMode ? 'cursor-pointer' : ''}
                                onClick={() => {
                                  if (onChangeYear && !isCompareMode) onChangeYear(pt.year);
                                }}
                              >
                                <title>
                                  {pt.year}: {formatCompactHa(pt.areaHa)}
                                  {onChangeYear && !isCompareMode ? ' (clic para ver año)' : ''}
                                </title>
                              </circle>
                            </g>
                          );
                        })}
                      </svg>
                      <div className="flex items-center justify-between text-[9px] text-[#6B8B78] tabular-nums mt-0.5">
                        <span>{inspectedSparkline.firstYear}</span>
                        <span>
                          {onChangeYear && !isCompareMode
                            ? 'Clic en un punto para cambiar el año'
                            : 'Serie anual 30 m'}
                        </span>
                        <span>{inspectedSparkline.points[inspectedSparkline.points.length - 1]?.year}</span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div className="pt-1.5 border-t border-[#6B8B78]/15 flex items-center justify-between gap-2 text-[10.5px]">
          <span className="text-[#6B8B78] flex items-center gap-1 truncate">
            <TrendingUp className="w-3 h-3 text-[#355044] shrink-0" />
            <span className="truncate">Clic en una clase para serie 2010–2025</span>
          </span>
          {filteredRows.length > 6 && (
            <button
              type="button"
              onClick={() => setShowAllClasses((prev) => !prev)}
              className="flex items-center gap-0.5 font-semibold text-[#355044] hover:text-[#E0643A] transition-colors shrink-0"
            >
              <span>{showAllClasses ? 'Menos' : `Todas (${filteredRows.length})`}</span>
              {showAllClasses ? <ChevronDown className="w-3 h-3" /> : <ChevronUp className="w-3 h-3" />}
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Mobile Toggle Pill (positioned above bottom attribution so it never overlaps) */}
      <button
        type="button"
        onClick={() => setIsMobileOpen((prev) => !prev)}
        className="sm:hidden absolute bottom-16 right-3 z-10 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-3 py-1.5 rounded-full shadow-lg text-xs font-semibold text-[#1B2A24] flex items-center gap-1.5"
        aria-expanded={isMobileOpen}
        aria-label="Mostrar u ocultar leyenda interactiva"
      >
        <Layers className="w-3.5 h-3.5 text-[#355044]" />
        <span>{isMobileOpen ? 'Cerrar leyenda' : 'Leyenda'}</span>
      </button>

      {/* Desktop Collapsed Pill */}
      {!isDesktopOpen && (
        <button
          type="button"
          onClick={() => setIsDesktopOpen(true)}
          className="hidden sm:flex absolute bottom-3 right-14 z-10 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-3.5 py-2 rounded-full shadow-lg text-xs font-semibold text-[#1B2A24] items-center gap-2 hover:bg-[#F4F1EA] transition-colors"
          aria-expanded={false}
          aria-label="Abrir leyenda interactiva"
        >
          <SlidersHorizontal className="w-3.5 h-3.5 text-[#355044]" />
          <span>{headerTitle}</span>
          <span className="text-[10px] bg-[#355044] text-[#F4F1EA] px-2 py-0.5 rounded-full">
            Leyenda
          </span>
        </button>
      )}

      {/* Expanded Interactive Legend Panel */}
      <div
        className={`absolute bottom-24 sm:bottom-3 right-3 sm:right-14 z-10 w-[calc(100vw-24px)] max-w-[336px] bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 p-3 rounded-2xl shadow-xl text-xs text-[#1B2A24] ${
          isMobileOpen ? 'block sm:hidden' : 'hidden'
        } ${isDesktopOpen ? 'sm:block' : 'sm:hidden'}`}
      >
        <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#6B8B78]/20 gap-2">
          <div className="flex items-center gap-1.5 min-w-0">
            <Layers className="w-3.5 h-3.5 text-[#355044] shrink-0" />
            <span className="font-semibold text-[#1B2A24] font-['Outfit',sans-serif] truncate">
              {headerTitle}
            </span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="text-[10px] text-[#355044] bg-[#D9D1B8] px-2 py-0.5 rounded-full font-semibold">
              {hasPixelTransitionRaster ? 'Píxel 30 m' : legendSourceBadge}
            </span>
            <button
              type="button"
              onClick={() => {
                setIsDesktopOpen(false);
                setIsMobileOpen(false);
              }}
              aria-label="Minimizar leyenda interactiva"
              title="Minimizar leyenda"
              className="p-1 rounded-lg text-[#355044] hover:bg-[#D9D1B8] transition-colors"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {renderLegendBody()}
      </div>
    </>
  );
};
