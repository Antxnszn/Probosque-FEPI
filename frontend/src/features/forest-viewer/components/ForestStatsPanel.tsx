import React, { useState } from 'react';
import {
  ChevronUp,
  ChevronDown,
  TreePine,
  Info,
  Clock,
  Layers,
  AlertTriangle,
  RefreshCw,
  TrendingUp,
  ArrowLeftRight,
} from 'lucide-react';
import type {
  RegionSummary,
  LegendClass,
  AnnualStatsResponse,
  LossStatsResponse,
  TransitionStatsResponse,
} from '../types/forest';
import { ForestEvolutionChart } from './ForestEvolutionChart';
import { ForestTransitionMatrix } from './ForestTransitionMatrix';
import { ForestLossChart } from './ForestLossChart';

interface ForestStatsPanelProps {
  selectedMunicipality: RegionSummary | null;
  selectedYear: number;
  activeIndicator: 'land_cover' | 'tree_cover_loss';
  annualStats: AnnualStatsResponse | null;
  lossStats: LossStatsResponse | null;
  transitionStats?: TransitionStatsResponse | null;
  legendClasses: LegendClass[];
  isLoadingStats?: boolean;
  isCompareMode?: boolean;
  compareYearA?: number;
  compareYearB?: number;
  onChangeCompareYears?: (yearA: number, yearB: number) => void;
  isExpanded?: boolean;
  onToggleExpand?: () => void;
  onRetryStats?: () => void;
  onOpenMetadataModal: () => void;
  onChangeYear?: (year: number) => void;
  onSelectMunicipality?: (code: string) => void;
  onSwitchToLandCover?: () => void;
}

export const ForestStatsPanel: React.FC<ForestStatsPanelProps> = ({
  selectedMunicipality,
  selectedYear,
  activeIndicator,
  annualStats,
  lossStats,
  transitionStats = null,
  legendClasses,
  isLoadingStats = false,
  isCompareMode = false,
  compareYearA = 2010,
  compareYearB = 2025,
  onChangeCompareYears,
  isExpanded: controlledExpanded,
  onToggleExpand,
  onRetryStats,
  onOpenMetadataModal,
  onChangeYear,
  onSelectMunicipality,
  onSwitchToLandCover,
}) => {
  const [internalExpanded, setInternalExpanded] = useState(false);
  const [expandedTab, setExpandedTab] = useState<'breakdown' | 'history' | 'transitions'>('breakdown');
  const isExpanded = controlledExpanded !== undefined ? controlledExpanded : internalExpanded;
  const handleToggleExpand = () => {
    if (onToggleExpand) {
      onToggleExpand();
    } else {
      setInternalExpanded((prev) => !prev);
    }
  };
  const openHistoryView = () => {
    setExpandedTab('history');
    if (!isExpanded) {
      handleToggleExpand();
    }
  };

  const regionName = selectedMunicipality?.name || annualStats?.region_name || 'Territorio seleccionado';
  const inegiCode = selectedMunicipality?.inegi_code || annualStats?.region_id || '';
  const totalAreaHa = selectedMunicipality?.area_ha ?? 0;

  // Retrieve data for current selected year (or compareYearB when in compare mode)
  const effectiveYear = isCompareMode ? compareYearB : selectedYear;
  const isDataReady = annualStats?.data_status === 'ready';
  const isDataUnavailable = annualStats?.data_status === 'unavailable';
  const currentSeries = annualStats?.series?.find((s) => s.year === effectiveYear);
  const compareSeriesA = annualStats?.series?.find((s) => s.year === compareYearA);
  const compareSeriesB = annualStats?.series?.find((s) => s.year === compareYearB);
  const hasYearData = isDataReady && currentSeries && currentSeries.total_forest_approved_ha !== null;
  const compareForestDeltaHa =
    isCompareMode &&
    compareSeriesA?.total_forest_approved_ha !== null &&
    compareSeriesA?.total_forest_approved_ha !== undefined &&
    compareSeriesB?.total_forest_approved_ha !== null &&
    compareSeriesB?.total_forest_approved_ha !== undefined
      ? compareSeriesB.total_forest_approved_ha - compareSeriesA.total_forest_approved_ha
      : null;

  // Separate Hansen Tree Cover Loss state strictly from MapBiomas stock (RN-05, RN-06)
  const isLossMode = activeIndicator === 'tree_cover_loss';
  const isLossReady = lossStats?.data_status === 'ready';
  const isLossUnavailable = lossStats?.data_status === 'unavailable';
  const currentLossItem = lossStats?.series?.find((s) => s.year === effectiveYear);
  const hasLossYearData =
    isLossReady &&
    currentLossItem !== undefined &&
    currentLossItem.gross_tree_cover_loss_ha !== null &&
    currentLossItem.gross_tree_cover_loss_ha !== undefined;
  const totalPeriodLossHa =
    lossStats?.total_period_loss_ha ??
    (lossStats?.series || []).reduce((acc, s) => acc + (s.gross_tree_cover_loss_ha || 0), 0);

  const headerIndicatorReady = isLossMode ? hasLossYearData : hasYearData;

  // Active classes with area > 0 sorted descending
  const activeClasses = (currentSeries?.classes || [])
    .filter((c) => c.area_ha !== undefined && c.area_ha !== null && c.area_ha > 0)
    .sort((a, b) => (b.area_ha || 0) - (a.area_ha || 0));

  const nodataHa =
    currentSeries?.nodata_area_ha ??
    (currentSeries?.classes?.find((c) => c.code === 27)?.area_ha ?? 0);
  const validClassesSumHa = activeClasses
    .filter((c) => c.code !== 27)
    .reduce((acc, c) => acc + (c.area_ha || 0), 0);
  const totalAnalyzedHa =
    currentSeries?.valid_classified_ha !== null && currentSeries?.valid_classified_ha !== undefined
      ? currentSeries.valid_classified_ha
      : validClassesSumHa;
  const totalRasterWithNodataHa = totalAnalyzedHa + nodataHa;
  const forestApprovedHa = currentSeries?.total_forest_approved_ha ?? 0;
  const nonForestValidHa = Math.max(0, totalAnalyzedHa - forestApprovedHa);
  const nativeForestHa =
    currentSeries?.native_forest_ha ??
    (currentSeries?.classes || [])
      .filter((c) => c.is_forest_approved && c.code !== 9)
      .reduce((acc, c) => acc + (c.area_ha || 0), 0);
  const plantationForestHa =
    currentSeries?.plantation_forest_ha ??
    (currentSeries?.classes || [])
      .filter((c) => c.code === 9)
      .reduce((acc, c) => acc + (c.area_ha || 0), 0);
  const nodataPct = totalRasterWithNodataHa > 0 ? (nodataHa / totalRasterWithNodataHa) * 100 : 0;
  const forestCoverPct = totalAnalyzedHa > 0 ? (forestApprovedHa / totalAnalyzedHa) * 100 : 0;
  const nonForestCoverPct = totalAnalyzedHa > 0 ? (nonForestValidHa / totalAnalyzedHa) * 100 : 0;

  // Difference between pixel raster analysis and official INEGI polygon
  const diffInegiHa = totalRasterWithNodataHa > 0 && totalAreaHa > 0 ? totalRasterWithNodataHa - totalAreaHa : 0;
  const concordancePct = totalAreaHa > 0 ? (1 - Math.abs(diffInegiHa) / totalAreaHa) * 100 : 100;

  return (
    <div
      className={`
        bg-[#EAE4D3] border-t border-[#6B8B78]/20 transition-all duration-300 shadow-[0_-4px_24px_rgba(27,42,36,0.06)] flex flex-col shrink-0 z-20 font-['Plus_Jakarta_Sans',sans-serif] text-[#1B2A24]
        ${isExpanded ? 'h-[440px] max-h-[60vh]' : 'min-h-[9rem] max-h-[42vh] sm:h-34'}
      `}
    >
      {/* Header Bar */}
      <div className="px-5 py-2.5 border-b border-[#6B8B78]/15 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <span
              className={`w-2.5 h-2.5 rounded-full ${headerIndicatorReady ? 'bg-[#A3C962]' : 'bg-[#E0643A]'}`}
            />
            <h3 className="font-['Outfit',sans-serif] text-sm sm:text-base font-semibold text-[#1B2A24] tracking-tight flex items-center gap-2">
              <span>{regionName}</span>
              <span className="text-xs text-[#6B8B78] bg-[#D9D1B8] px-2 py-0.5 rounded-full font-normal">
                Clave {inegiCode}
              </span>
            </h3>
          </div>
          <span className="text-xs text-[#6B8B78] hidden md:inline">
            Superficie oficial:{' '}
            <strong className="text-[#355044] font-semibold">{totalAreaHa.toLocaleString('es-MX')} ha</strong>
          </span>
        </div>

        {/* Quick Year Toggler & Expand Toggle */}
        <div className="flex items-center gap-2.5">
          {onChangeYear && (
            <div className="flex items-center gap-1 bg-[#D9D1B8] p-1 rounded-full shadow-inner">
              <button
                onClick={() => onChangeYear(2010)}
                className={`px-3 py-1 rounded-full text-xs font-semibold transition-all ${
                  selectedYear === 2010
                    ? 'bg-[#355044] text-white shadow-sm'
                    : 'text-[#355044] hover:text-[#1B2A24]'
                }`}
                title="Línea Base 2010"
              >
                2010
              </button>
              <button
                onClick={() => onChangeYear(2025)}
                className={`px-3 py-1 rounded-full text-xs font-semibold transition-all ${
                  selectedYear === 2025
                    ? 'bg-[#355044] text-white shadow-sm'
                    : 'text-[#355044] hover:text-[#1B2A24]'
                }`}
                title="Corte Reciente 2025"
              >
                2025
              </button>
            </div>
          )}

          {!isLossMode && hasYearData && (
            <button
              type="button"
              onClick={openHistoryView}
              className="text-xs text-[#355044] hover:text-[#E0643A] hidden md:flex items-center gap-1 transition-colors px-2.5 py-1.5 rounded-full bg-[#D9D1B8]/60 font-medium"
              title="Ver gráfica de evolución histórica 2010–2025"
            >
              <TrendingUp className="w-3.5 h-3.5" />
              <span>Serie 2010–2025</span>
            </button>
          )}

          <button
            onClick={onOpenMetadataModal}
            className="text-xs text-[#355044] hover:text-[#E0643A] hidden sm:flex items-center gap-1 transition-colors px-2.5 py-1.5 rounded-full bg-[#D9D1B8]/60"
          >
            <Info className="w-3.5 h-3.5" />
            <span>Fuentes</span>
          </button>

          <button
            onClick={handleToggleExpand}
            aria-label={isExpanded ? 'Contraer estadísticas' : 'Expandir estadísticas'}
            className="px-3 py-1.5 rounded-full bg-[#D9D1B8] hover:bg-[#B9C8B2] text-[#1B2A24] transition-colors flex items-center gap-1.5 text-xs font-semibold shadow-sm"
          >
            <span className="hidden sm:inline">{isExpanded ? 'Contraer' : 'Expandir estadísticas'}</span>
            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Main Stats Content */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        {isLoadingStats && !hasYearData && !hasLossYearData ? (
          <div className="rounded-2xl bg-[#F4F1EA] p-4 flex items-center gap-3 text-xs shadow-inner animate-pulse">
            <div className="w-9 h-9 rounded-xl bg-[#D9D1B8] shrink-0" />
            <div className="space-y-1.5 flex-1">
              <div className="h-3.5 w-48 rounded bg-[#D9D1B8]" />
              <div className="h-3 w-72 rounded bg-[#D9D1B8]/70" />
            </div>
          </div>
        ) : isLossMode ? (
          hasLossYearData && lossStats ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 divide-y sm:divide-y-0 sm:divide-x divide-[#6B8B78]/20">
                <div className="space-y-1">
                  <span className="text-xs text-[#6B8B78] font-medium block">
                    Pérdida Bruta Arbórea ({effectiveYear})
                  </span>
                  <div className="flex items-baseline gap-1.5">
                    <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#E0643A] tabular-nums">
                      {(currentLossItem?.gross_tree_cover_loss_ha || 0).toLocaleString('es-MX', {
                        maximumFractionDigits: 1,
                      })}
                    </span>
                    <span className="text-xs text-[#6B8B78]">ha</span>
                  </div>
                  <span className="text-[11px] text-[#6B8B78] block">
                    Perturbación anual de dosel (no equivale a deforestación neta)
                  </span>
                </div>

                <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                  <span className="text-xs text-[#6B8B78] font-medium block">Acumulado Bruto (2010–2025)</span>
                  <div className="flex items-baseline gap-1.5">
                    <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#1B2A24] tabular-nums">
                      {totalPeriodLossHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })}
                    </span>
                    <span className="text-xs text-[#6B8B78]">ha</span>
                  </div>
                  <span className="text-[11px] text-[#6B8B78] block">
                    Suma de eventos 2010–2025 bajo misma máscara
                  </span>
                </div>

                <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                  <span className="text-xs text-[#6B8B78] font-medium block">Umbral Científico de Copa</span>
                  <div className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#355044] tabular-nums">
                    ≥ {lossStats.canopy_threshold_pct || 30}%
                  </div>
                  <span className="text-[11px] text-[#6B8B78] block">
                    Referencia año base 2000 · Píxel 30 m
                  </span>
                </div>

                <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                  <span className="text-xs text-[#6B8B78] font-medium block">Fuente Independiente</span>
                  <div className="font-['Outfit',sans-serif] text-lg sm:text-xl font-medium text-[#E0643A] mt-0.5">
                    Hansen GFC v1.13
                  </div>
                  <span className="text-[11px] text-[#6B8B78] block">
                    UMD / GLAD · No equivale a cambio definitivo de uso del suelo (RN-05/06)
                  </span>
                </div>
              </div>

              {isExpanded && (
                <div className="pt-4 border-t border-[#6B8B78]/20">
                  <ForestLossChart
                    lossStats={lossStats}
                    selectedYear={effectiveYear}
                    onSelectYear={onChangeYear}
                  />
                </div>
              )}
            </>
          ) : isLossUnavailable ? (
            <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/30 p-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs shadow-inner">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-[#EAE4D3] flex items-center justify-center text-[#E0643A] shrink-0">
                  <AlertTriangle className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="font-semibold text-[#1B2A24]">
                    Servicio de pérdida arbórea (Hansen GFC) no disponible temporalmente
                  </h4>
                  <p className="text-xs text-[#6B8B78]">
                    No fue posible consultar la serie de perturbación de dosel para {regionName} ({inegiCode}).
                  </p>
                </div>
              </div>
              {onRetryStats && (
                <button
                  type="button"
                  onClick={onRetryStats}
                  className="px-4 py-2 rounded-full bg-[#E0643A] hover:bg-[#c9532b] text-white font-semibold shadow-sm shrink-0 flex items-center gap-1.5"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Reintentar consulta</span>
                </button>
              )}
            </div>
          ) : (
            <div className="rounded-2xl bg-[#F4F1EA] p-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs shadow-inner border border-[#E0643A]/20">
              <div className="flex items-start gap-3">
                <div className="w-9 h-9 rounded-xl bg-[#F9DFD5] flex items-center justify-center text-[#E0643A] shrink-0">
                  <Clock className="w-5 h-5" />
                </div>
                <div className="space-y-1">
                  <h4 className="font-semibold text-[#1B2A24]">
                    Pérdida Bruta de Cobertura Arbórea (Hansen GFC v1.13) en cola de ingesta
                  </h4>
                  <p className="text-xs text-[#6B8B78] leading-relaxed">
                    La serie anual de perturbación de dosel (umbral ≥ 30%) para {regionName} ({inegiCode}) se encuentra pendiente de procesamiento ETL. Conforme a RN-05 y RN-06, no se muestran ni mezclan las métricas de stock de MapBiomas bajo este indicador.
                  </p>
                </div>
              </div>
              {onSwitchToLandCover && (
                <button
                  type="button"
                  onClick={onSwitchToLandCover}
                  className="px-4 py-2 rounded-full bg-[#355044] hover:bg-[#1B2A24] text-white font-semibold shadow-sm shrink-0 flex items-center gap-1.5"
                >
                  <TreePine className="w-3.5 h-3.5" />
                  <span>Ver Cobertura MapBiomas</span>
                </button>
              )}
            </div>
          )
        ) : hasYearData ? (
          <>
            {/* Open-Air Metric Strip (Cardless Botanical Taste) */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 divide-y sm:divide-y-0 sm:divide-x divide-[#6B8B78]/20">
              {/* Metric 1: Cobertura Forestal Aprobada */}
              <div className="space-y-1">
                <span className="text-xs text-[#6B8B78] font-medium block">Cobertura Forestal Aprobada</span>
                <div className="flex items-baseline gap-1.5 flex-wrap">
                  <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#355044] tabular-nums">
                    {forestApprovedHa.toLocaleString('es-MX')}
                  </span>
                  <span className="text-xs text-[#6B8B78]">ha</span>
                  <span className="text-[11px] font-semibold bg-[#B9C8B2]/70 text-[#1B2A24] px-2 py-0.5 rounded-full tabular-nums">
                    {forestCoverPct.toFixed(1)}%
                  </span>
                </div>
                <span className="text-[11px] text-[#6B8B78] block truncate" title="Agrupación probosque-v1.0: bosque nativo (88, 89, 3) y plantación forestal (9)">
                  Nativo: {nativeForestHa.toLocaleString('es-MX')} ha · Plantación: {plantationForestHa.toLocaleString('es-MX')} ha
                </span>
              </div>

              {/* Metric 2: Superficie Analizada o Cambio Comparativo */}
              {isCompareMode && compareForestDeltaHa !== null ? (
                <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                  <span className="text-xs text-[#6B8B78] font-medium block">
                    Cambio detectado ({compareYearA} → {compareYearB})
                  </span>
                  <div className="flex items-baseline gap-1.5">
                    <span
                      className={`font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light tabular-nums ${
                        compareForestDeltaHa >= 0 ? 'text-[#355044]' : 'text-[#E0643A]'
                      }`}
                    >
                      {compareForestDeltaHa >= 0 ? '+' : ''}
                      {Math.round(compareForestDeltaHa).toLocaleString('es-MX')}
                    </span>
                    <span className="text-xs text-[#6B8B78]">ha forestal</span>
                  </div>
                  <span className="text-[11px] text-[#6B8B78] block truncate tabular-nums">
                    Analizada: {totalAnalyzedHa.toLocaleString('es-MX')} ha · Concordancia {concordancePct.toFixed(2)}%
                  </span>
                </div>
              ) : (
                <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                  <span className="text-xs text-[#6B8B78] font-medium block">Superficie total analizada (30 m)</span>
                  <div className="flex items-baseline gap-1.5">
                    <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#1B2A24] tabular-nums">
                      {totalAnalyzedHa.toLocaleString('es-MX')}
                    </span>
                    <span className="text-xs text-[#6B8B78]">ha</span>
                  </div>
                  <span className="text-[11px] text-[#6B8B78] block truncate tabular-nums">
                    Concordancia INEGI: {concordancePct.toFixed(3)}% ({diffInegiHa >= 0 ? `+${diffInegiHa.toFixed(1)}` : diffInegiHa.toFixed(1)} ha)
                  </span>
                </div>
              )}

              {/* Metric 3: Usos No Forestales */}
              <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                <span className="text-xs text-[#6B8B78] font-medium block">Otros usos del suelo</span>
                <div className="flex items-baseline gap-1.5 flex-wrap">
                  <span className="font-['Outfit',sans-serif] text-2xl sm:text-3xl font-light text-[#E0643A] tabular-nums">
                    {nonForestValidHa.toLocaleString('es-MX')}
                  </span>
                  <span className="text-xs text-[#6B8B78]">ha</span>
                  <span className="text-[11px] font-semibold text-[#E0643A] tabular-nums">
                    {nonForestCoverPct.toFixed(1)}%
                  </span>
                </div>
                <span className="text-[11px] text-[#6B8B78] block truncate">
                  Coberturas no forestales válidas (excluye clase 27)
                </span>
              </div>

              {/* Metric 4: Trazabilidad y Observación */}
              <div className="space-y-1 pt-2 sm:pt-0 sm:pl-4">
                <span className="text-xs text-[#6B8B78] font-medium block">Fuente y calidad de corte</span>
                <div className="font-['Outfit',sans-serif] text-lg sm:text-xl font-medium text-[#355044] mt-0.5">
                  MapBiomas Col. 1.0
                </div>
                <span className="text-[11px] text-[#6B8B78] block truncate tabular-nums">
                  Sin observación (clase 27): {nodataHa.toLocaleString('es-MX', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} ha ({nodataPct.toFixed(2)}%)
                </span>
              </div>
            </div>

            {/* Detailed Expanded Section with View Tabs (HU-VIS-14 & HU-VIS-15) */}
            {isExpanded && (
              <div className="pt-4 border-t border-[#6B8B78]/20 space-y-3 animate-fadeIn">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <div className="inline-flex items-center gap-1 bg-[#D9D1B8] p-1 rounded-full shadow-inner">
                    <button
                      type="button"
                      onClick={() => setExpandedTab('breakdown')}
                      className={`px-3.5 py-1 rounded-full text-xs font-semibold transition-all flex items-center gap-1.5 ${
                        expandedTab === 'breakdown'
                          ? 'bg-[#355044] text-white shadow-sm'
                          : 'text-[#355044] hover:text-[#1B2A24]'
                      }`}
                    >
                      <Layers className="w-3.5 h-3.5" />
                      <span>Desglose por categoría ({effectiveYear})</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setExpandedTab('history')}
                      className={`px-3.5 py-1 rounded-full text-xs font-semibold transition-all flex items-center gap-1.5 ${
                        expandedTab === 'history'
                          ? 'bg-[#355044] text-white shadow-sm'
                          : 'text-[#355044] hover:text-[#1B2A24]'
                      }`}
                    >
                      <TrendingUp className="w-3.5 h-3.5" />
                      <span>Evolución histórica (2010–2025)</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setExpandedTab('transitions')}
                      className={`px-3.5 py-1 rounded-full text-xs font-semibold transition-all flex items-center gap-1.5 ${
                        expandedTab === 'transitions'
                          ? 'bg-[#355044] text-white shadow-sm'
                          : 'text-[#355044] hover:text-[#1B2A24]'
                      }`}
                    >
                      <ArrowLeftRight className="w-3.5 h-3.5" />
                      <span>Transiciones ({compareYearA}→{compareYearB})</span>
                    </button>
                  </div>
                </div>

                {expandedTab === 'history' ? (
                  <ForestEvolutionChart
                    series={annualStats?.series || []}
                    legendClasses={legendClasses}
                    selectedYear={effectiveYear}
                    compareYearA={compareYearA}
                    compareYearB={compareYearB}
                    isCompareMode={isCompareMode}
                    onSelectYear={onChangeYear}
                  />
                ) : expandedTab === 'transitions' ? (
                  <ForestTransitionMatrix
                    transitionStats={transitionStats}
                    annualStatsSeries={annualStats?.series || []}
                    yearFrom={compareYearA}
                    yearTo={compareYearB}
                    onChangeYears={onChangeCompareYears}
                    onRetry={onRetryStats}
                  />
                ) : (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                {/* Left: Class breakdown */}
                <div className="rounded-2xl bg-[#F4F1EA] p-4 space-y-3 shadow-inner">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#1B2A24] flex items-center gap-1.5">
                      <Layers className="w-4 h-4 text-[#355044]" />
                      <span>Desglose por categoría oficial (mayor a menor superficie)</span>
                    </span>
                    <span className="text-xs text-[#6B8B78]">
                      {activeClasses.length} categorías presentes en {effectiveYear}
                    </span>
                  </div>

                  <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                    {activeClasses.map((c) => {
                      const pct = totalAnalyzedHa > 0 ? ((c.area_ha || 0) / totalAnalyzedHa) * 100 : 0;
                      const isPlantation = c.code === 9 || (c.is_forest_approved && c.is_native_forest === false);
                      return (
                        <div
                          key={c.code}
                          className="rounded-xl bg-[#EAE4D3] p-2.5 space-y-1.5"
                        >
                          <div className="flex items-center justify-between text-xs">
                            <div className="flex items-center gap-2 truncate pr-2">
                              <span
                                className="w-3 h-3 rounded shrink-0 shadow-sm"
                                style={{ backgroundColor: c.hex_color }}
                              />
                              <span className="font-semibold text-[#1B2A24] truncate">{c.name_es}</span>
                              {c.is_forest_approved && (
                                <span
                                  className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                                    isPlantation
                                      ? 'bg-[#D9D1B8] text-[#355044]'
                                      : 'bg-[#B9C8B2] text-[#1B2A24]'
                                  }`}
                                >
                                  {isPlantation ? 'Plantación aprobada (no nativo)' : 'Cobertura aprobada'}
                                </span>
                              )}
                            </div>
                            <div className="text-right shrink-0">
                              <span className="font-['Outfit',sans-serif] font-medium text-[#1B2A24] tabular-nums">
                                {(c.area_ha || 0).toLocaleString('es-MX')} ha
                              </span>
                              <span className="text-xs text-[#6B8B78] ml-1.5 tabular-nums">
                                ({pct.toFixed(1)}%)
                              </span>
                            </div>
                          </div>

                          {/* Progress bar */}
                          <div className="w-full bg-[#D9D1B8] rounded-full h-1.5 overflow-hidden">
                            <div
                              className="h-full rounded-full transition-all duration-500"
                              style={{
                                width: `${Math.max(pct, 0.5)}%`,
                                backgroundColor: c.hex_color,
                              }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Right: Methodological Notes */}
                <div className="rounded-2xl bg-[#F4F1EA] p-4 space-y-3 shadow-inner">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#1B2A24] flex items-center gap-1.5">
                      <TreePine className="w-4 h-4 text-[#355044]" />
                      <span>Concordancia frente a INEGI y trazabilidad</span>
                    </span>
                    <span className="text-[11px] font-semibold text-[#355044] bg-[#D9D1B8] px-2 py-0.5 rounded-full">
                      CC BY 4.0
                    </span>
                  </div>

                  <div className="rounded-xl bg-[#EAE4D3] p-3 text-xs text-[#1B2A24] space-y-2.5">
                    <div className="space-y-1 pb-2 border-b border-[#6B8B78]/20">
                      <div className="flex items-baseline justify-between">
                        <span className="text-[#6B8B78] text-[11px]">Concordancia territorial</span>
                        <strong className="font-['Outfit',sans-serif] text-lg font-semibold text-[#355044] tabular-nums">
                          {concordancePct.toFixed(3)}%
                        </strong>
                      </div>
                      <div className="w-full bg-[#D9D1B8] rounded-full h-1.5 overflow-hidden">
                        <div
                          className="h-full rounded-full bg-[#355044]"
                          style={{ width: `${Math.min(100, Math.max(0, concordancePct))}%` }}
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-xs pb-2 border-b border-[#6B8B78]/20">
                      <div>
                        <span className="text-[#6B8B78] block text-[11px]">Superficie oficial vectorial (INEGI dic-2023):</span>
                        <strong className="text-[#1B2A24] tabular-nums">{totalAreaHa.toLocaleString('es-MX')} ha</strong>
                      </div>
                      <div>
                        <span className="text-[#6B8B78] block text-[11px]">Superficie ráster analizada (30 m):</span>
                        <strong className="text-[#1B2A24] tabular-nums">{totalAnalyzedHa.toLocaleString('es-MX')} ha</strong>
                      </div>
                      <div>
                        <span className="text-[#6B8B78] block text-[11px]">Diferencia de rasterización:</span>
                        <strong className="text-[#6B8B78] tabular-nums">
                          {diffInegiHa >= 0 ? `+${diffInegiHa.toFixed(1)}` : diffInegiHa.toFixed(1)} ha
                        </strong>
                      </div>
                      <div>
                        <span className="text-[#6B8B78] block text-[11px]">Área sin observación (no-data, clase 27):</span>
                        <strong className="text-[#355044] tabular-nums">
                          {nodataHa.toLocaleString('es-MX', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} ha ({nodataPct.toFixed(2)}%)
                        </strong>
                      </div>
                    </div>

                    <p className="text-xs leading-relaxed text-[#6B8B78]">
                      <strong className="text-[#355044]">Criterio institucional probosque-v1.0:</strong> La Cobertura
                      Forestal Aprobada integra bosque templado (88), selva seca (89), bosque húmedo tropical (3) y
                      plantación forestal (9). La clase 9 corresponde a plantaciones forestales inducidas o comerciales
                      (no nativas) y se desglosa de forma diferenciada respecto al bosque nativo.
                    </p>
                  </div>
                </div>
                  </div>
                )}
              </div>
            )}
          </>
        ) : isDataUnavailable ? (
          /* Service Unavailable State (HTTP 503 / Network Error - HU-VIS-19 / RN-08) */
          <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/30 p-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs shadow-inner">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-[#EAE4D3] flex items-center justify-center text-[#E0643A] shrink-0">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-semibold text-[#1B2A24]">Servicio estadístico no disponible temporalmente</h4>
                <p className="text-xs text-[#6B8B78]">
                  No fue posible consultar las estadísticas de {regionName} ({inegiCode}) por una falla temporal de conexión. La ausencia de respuesta no equivale a cero cobertura forestal.
                </p>
              </div>
            </div>

            {onRetryStats && (
              <button
                type="button"
                onClick={onRetryStats}
                className="px-4 py-2 rounded-full bg-[#E0643A] hover:bg-[#c9532b] text-white font-semibold shadow-sm shrink-0 flex items-center gap-1.5 transition-all"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Reintentar consulta</span>
              </button>
            )}
          </div>
        ) : (
          /* Empty / Pending Ingest State */
          <div className="rounded-2xl bg-[#F4F1EA] p-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs shadow-inner">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-[#D9D1B8] flex items-center justify-center text-[#E0643A] shrink-0">
                <Clock className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-semibold text-[#1B2A24]">Territorio en cola de ingesta multitemporal</h4>
                <p className="text-xs text-[#6B8B78]">
                  {regionName} ({inegiCode}) cuenta con delimitación oficial. Las estadísticas raster se calculan en el lote estatal.
                </p>
              </div>
            </div>

            {onSelectMunicipality && inegiCode !== '15110' && (
              <button
                onClick={() => onSelectMunicipality('15110')}
                className="px-4 py-2 rounded-full bg-gradient-to-br from-[#EB7147] to-[#D95B30] text-white font-semibold shadow-sm shrink-0 flex items-center gap-1.5 transition-transform hover:-translate-y-0.5"
              >
                <TreePine className="w-3.5 h-3.5" />
                <span>Ver Valle de Bravo (15110)</span>
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
