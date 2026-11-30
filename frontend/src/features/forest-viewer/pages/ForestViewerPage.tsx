import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ViewerHeader } from '../components/ViewerHeader';
import { ViewerSidebar } from '../components/ViewerSidebar';
import { ForestMap } from '../components/ForestMap';
import { ForestStatsPanel } from '../components/ForestStatsPanel';
import { SourceMetadataModal } from '../components/SourceMetadataModal';
import {
  fetchForestMetadata,
  fetchMunicipalities,
  fetchMunicipalitiesGeoJSON,
  fetchStateGeoJSON,
  fetchAnnualStats,
  fetchLossStats,
  fetchTransitionStats,
  fetchMunicipalChanges,
  fetchLayers,
} from '../services/forestApi';
import type {
  ForestMetadata,
  RegionSummary,
  AnnualStatsResponse,
  LossStatsResponse,
  TransitionStatsResponse,
  MunicipalChangeMapResponse,
  LayerSpec,
} from '../types/forest';

const MIN_MVP_YEAR = 2010;
const MAX_MVP_YEAR = 2025;

function parseValidRegion(raw: string | null): { code: string; sanitized: boolean } {
  if (!raw) return { code: '15110', sanitized: false };
  if (raw === '15') return { code: '15', sanitized: false };
  if (/^15\d{3}$/.test(raw)) {
    const munNum = Number(raw.slice(2));
    if (munNum >= 1 && munNum <= 125) {
      return { code: raw, sanitized: false };
    }
  }
  return { code: '15110', sanitized: true };
}

function parseValidYear(raw: string | null, fallback: number): { year: number; sanitized: boolean } {
  if (!raw) return { year: fallback, sanitized: false };
  const parsed = Number(raw);
  if (Number.isInteger(parsed) && parsed >= MIN_MVP_YEAR && parsed <= MAX_MVP_YEAR) {
    return { year: parsed, sanitized: false };
  }
  return { year: fallback, sanitized: true };
}

export const ForestViewerPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();

  // Primary State
  const [metadata, setMetadata] = useState<ForestMetadata | null>(null);
  const [municipalities, setMunicipalities] = useState<RegionSummary[]>([]);
  const [municipalitiesGeoJSON, setMunicipalitiesGeoJSON] = useState<GeoJSON.FeatureCollection | null>(null);
  const [stateGeoJSON, setStateGeoJSON] = useState<GeoJSON.FeatureCollection | null>(null);

  // Hydrate & sanitize initial selection state from URL search params (HU-VIS-20)
  const initialHydration = useMemo(() => {
    const reg = parseValidRegion(searchParams.get('region'));
    const yr = parseValidYear(searchParams.get('year'), MAX_MVP_YEAR);
    const rawInd = searchParams.get('indicator');
    const validInd: 'land_cover' | 'tree_cover_loss' =
      rawInd === 'tree_cover_loss' ? 'tree_cover_loss' : 'land_cover';
    const indSanitized = !!rawInd && rawInd !== 'land_cover' && rawInd !== 'tree_cover_loss';

    const rawCompare = searchParams.get('compare');
    const compareActive = rawCompare === '1' || rawCompare === 'true';
    const yrA = parseValidYear(searchParams.get('yearA'), MIN_MVP_YEAR);
    const yrB = parseValidYear(searchParams.get('yearB'), MAX_MVP_YEAR);
    const finalYearA = yrA.year;
    const finalYearB = yrB.year === finalYearA ? (finalYearA === MAX_MVP_YEAR ? MIN_MVP_YEAR : MAX_MVP_YEAR) : yrB.year;
    const statsExpanded = searchParams.get('stats') === 'expanded';

    return {
      region: reg.code,
      year: yr.year,
      indicator: validInd,
      compare: compareActive,
      yearA: finalYearA,
      yearB: finalYearB,
      statsExpanded,
      wasSanitized: reg.sanitized || yr.sanitized || indSanitized || yrA.sanitized || yrB.sanitized,
    };
    // Hydrate once on mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const [selectedCode, setSelectedCode] = useState<string>(initialHydration.region);
  const [activeIndicator, setActiveIndicator] = useState<'land_cover' | 'tree_cover_loss'>(initialHydration.indicator);
  const [selectedYear, setSelectedYear] = useState<number>(initialHydration.year);

  // Compare mode & Change highlight (HU-VIS-10, HU-VIS-11, HU-VIS-12)
  const [isCompareMode, setIsCompareMode] = useState<boolean>(initialHydration.compare);
  const [compareYearA, setCompareYearA] = useState<number>(initialHydration.yearA);
  const [compareYearB, setCompareYearB] = useState<number>(initialHydration.yearB);
  const [isChangeHighlightActive, setIsChangeHighlightActive] = useState<boolean>(false);

  // Expanded panel & URL notice state
  const [isStatsExpanded, setIsStatsExpanded] = useState<boolean>(initialHydration.statsExpanded);
  const [urlSanitizedNotice, setUrlSanitizedNotice] = useState<boolean>(initialHydration.wasSanitized);

  // Modals & responsive state
  const [isMetadataModalOpen, setIsMetadataModalOpen] = useState<boolean>(false);
  const [isSidebarMobileOpen, setIsSidebarMobileOpen] = useState<boolean>(false);

  // Stats, Raster Layers & Retry triggers
  const [annualStats, setAnnualStats] = useState<AnnualStatsResponse | null>(null);
  const [lossStats, setLossStats] = useState<LossStatsResponse | null>(null);
  const [transitionStats, setTransitionStats] = useState<TransitionStatsResponse | null>(null);
  const [municipalChanges, setMunicipalChanges] = useState<MunicipalChangeMapResponse | null>(null);
  const [activeRasterLayer, setActiveRasterLayer] = useState<LayerSpec | null>(null);
  const [compareRasterLayerA, setCompareRasterLayerA] = useState<LayerSpec | null>(null);
  const [compareRasterLayerB, setCompareRasterLayerB] = useState<LayerSpec | null>(null);
  const [layerError, setLayerError] = useState<string | null>(null);
  const [isLoadingData, setIsLoadingData] = useState<boolean>(true);
  const [statsReloadTick, setStatsReloadTick] = useState<number>(0);
  const [layerReloadTick, setLayerReloadTick] = useState<number>(0);

  // Load initial metadata and geometries
  useEffect(() => {
    let isMounted = true;
    async function loadInitialData() {
      try {
        setIsLoadingData(true);
        const [metaData, munList, munGeo, stateGeo] = await Promise.all([
          fetchForestMetadata(),
          fetchMunicipalities(),
          fetchMunicipalitiesGeoJSON(),
          fetchStateGeoJSON(),
        ]);

        if (isMounted) {
          setMetadata(metaData);
          setMunicipalities(munList);
          setMunicipalitiesGeoJSON(munGeo);
          setStateGeoJSON(stateGeo);
        }
      } catch (err) {
        console.error('Failed to load initial forest viewer data', err);
      } finally {
        if (isMounted) setIsLoadingData(false);
      }
    }

    loadInitialData();
    return () => {
      isMounted = false;
    };
  }, []);

  // Update URL search parameters when selection changes (HU-VIS-20)
  useEffect(() => {
    const params = new URLSearchParams();
    if (selectedCode) params.set('region', selectedCode);
    params.set('year', selectedYear.toString());
    params.set('indicator', activeIndicator);
    if (isCompareMode) {
      params.set('compare', '1');
      params.set('yearA', compareYearA.toString());
      params.set('yearB', compareYearB.toString());
    }
    if (isStatsExpanded) {
      params.set('stats', 'expanded');
    }
    setSearchParams(params, { replace: true });
  }, [selectedCode, selectedYear, activeIndicator, isCompareMode, compareYearA, compareYearB, isStatsExpanded, setSearchParams]);

  // Load stats when region changes or user retries
  useEffect(() => {
    let isMounted = true;
    async function loadStats() {
      if (!selectedCode) return;
      try {
        const [annual, loss] = await Promise.all([
          fetchAnnualStats(selectedCode, MIN_MVP_YEAR, MAX_MVP_YEAR),
          fetchLossStats(selectedCode, MIN_MVP_YEAR, MAX_MVP_YEAR),
        ]);
        if (isMounted) {
          setAnnualStats(annual);
          setLossStats(loss);
        }
      } catch (err) {
        console.warn('Error loading stats', err);
      }
    }

    loadStats();
    return () => {
      isMounted = false;
    };
  }, [selectedCode, statsReloadTick]);

  // Load transition matrix for selected region and year pair (HU-VIS-12)
  useEffect(() => {
    let isMounted = true;
    async function loadTransitions() {
      if (!selectedCode || compareYearA >= compareYearB) {
        setTransitionStats(null);
        return;
      }
      const trans = await fetchTransitionStats(selectedCode, compareYearA, compareYearB);
      if (isMounted) setTransitionStats(trans);
    }
    loadTransitions();
    return () => {
      isMounted = false;
    };
  }, [selectedCode, compareYearA, compareYearB, statsReloadTick]);

  // Load municipal change choropleth when change highlight is enabled (HU-VIS-11)
  useEffect(() => {
    let isMounted = true;
    async function loadMunicipalChanges() {
      if (!isChangeHighlightActive) return;
      const fromYr = Math.min(compareYearA, compareYearB);
      const toYr = Math.max(compareYearA, compareYearB);
      if (fromYr >= toYr) return;
      const changes = await fetchMunicipalChanges(fromYr, toYr);
      if (isMounted) setMunicipalChanges(changes);
    }
    loadMunicipalChanges();
    return () => {
      isMounted = false;
    };
  }, [isChangeHighlightActive, compareYearA, compareYearB, statsReloadTick]);

  // Load active raster layer when year or indicator changes or user retries
  useEffect(() => {
    let isMounted = true;
    async function loadLayer() {
      try {
        setLayerError(null);
        const layers = await fetchLayers(selectedYear);
        if (!isMounted) return;
        if (!layers || layers.length === 0) {
          setActiveRasterLayer(null);
          setLayerError('No se pudo obtener la especificación de capas satelitales.');
          return;
        }
        const matched = layers.find((l) => l.indicator === activeIndicator) || layers[0] || null;
        setActiveRasterLayer(matched);
      } catch (err) {
        if (isMounted) {
          setActiveRasterLayer(null);
          setLayerError('Fallo de conexión al cargar la capa satelital.');
        }
        console.warn('Error loading layers', err);
      }
    }
    loadLayer();
    return () => {
      isMounted = false;
    };
  }, [selectedYear, activeIndicator, layerReloadTick]);

  // Load synchronized Year A and Year B raster layers when compare mode is active (HU-VIS-10)
  useEffect(() => {
    let isMounted = true;
    async function loadCompareLayers() {
      if (!isCompareMode) {
        setCompareRasterLayerA(null);
        setCompareRasterLayerB(null);
        return;
      }
      try {
        const [layersA, layersB] = await Promise.all([
          fetchLayers(compareYearA),
          fetchLayers(compareYearB),
        ]);
        if (!isMounted) return;
        const matchedA = layersA.find((l) => l.indicator === activeIndicator) || layersA[0] || null;
        const matchedB = layersB.find((l) => l.indicator === activeIndicator) || layersB[0] || null;
        setCompareRasterLayerA(matchedA);
        setCompareRasterLayerB(matchedB);
      } catch (err) {
        if (isMounted) {
          setCompareRasterLayerA(null);
          setCompareRasterLayerB(null);
        }
        console.warn('Error loading compare layers', err);
      }
    }
    loadCompareLayers();
    return () => {
      isMounted = false;
    };
  }, [isCompareMode, compareYearA, compareYearB, activeIndicator, layerReloadTick]);

  const selectedMunicipality = useMemo(() => {
    if (selectedCode === '15') {
      return {
        inegi_code: '15',
        cve_mun: '000',
        name: 'Estado de México',
        area_ha: 2235175.16,
        bbox: [-100.6131, 18.3669, -98.5969, 20.2859] as [number, number, number, number],
        center: [19.35, -99.65] as [number, number],
      };
    }
    return municipalities.find((m) => m.inegi_code === selectedCode) || null;
  }, [municipalities, selectedCode]);

  const handleSelectMunicipality = useCallback((code: string) => {
    setSelectedCode(code);
    setIsSidebarMobileOpen(false);
  }, []);

  const isHansenReady = lossStats?.data_status === 'ready';

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-[#F4F1EA] text-[#1B2A24] font-['Plus_Jakarta_Sans',sans-serif]">
      {/* 1. Top Navbar */}
      <ViewerHeader
        onToggleSidebarMobile={() => setIsSidebarMobileOpen((prev) => !prev)}
        onOpenMetadataModal={() => setIsMetadataModalOpen(true)}
        selectedMuniName={selectedMunicipality?.name || 'Estado de México'}
        selectedMuniCode={selectedMunicipality?.inegi_code || selectedCode}
        onResetStateView={() => handleSelectMunicipality('15')}
      />
      {isLoadingData && (
        <div className="h-1 w-full bg-[#D9D1B8] overflow-hidden">
          <div className="w-1/2 h-full bg-[#E0643A] animate-pulse" />
        </div>
      )}
      {urlSanitizedNotice && (
        <div className="bg-[#EAE4D3] border-b border-[#6B8B78]/20 px-4 py-1.5 text-xs text-[#355044] flex items-center justify-between">
          <span>
            Algunos parámetros del enlace estaban fuera del rango oficial (2010–2025 o claves INEGI 15001–15125) y se ajustaron a valores válidos.
          </span>
          <button
            type="button"
            onClick={() => setUrlSanitizedNotice(false)}
            className="text-xs font-semibold text-[#E0643A] hover:underline ml-4"
          >
            Cerrar aviso
          </button>
        </div>
      )}

      {/* 2. Main Body (Sidebar + Map Viewport + Bottom Stats) */}
      <div className="flex flex-1 overflow-hidden relative">
        {/* Mobile backdrop */}
        {isSidebarMobileOpen && (
          <div
            className="fixed inset-0 z-20 bg-black/60 backdrop-blur-xs lg:hidden"
            onClick={() => setIsSidebarMobileOpen(false)}
          />
        )}

        {/* Left Sidebar */}
        <ViewerSidebar
          municipalities={municipalities}
          selectedCode={selectedCode}
          onSelectMunicipality={handleSelectMunicipality}
          activeIndicator={activeIndicator}
          onChangeIndicator={setActiveIndicator}
          isHansenReady={isHansenReady}
          selectedYear={selectedYear}
          onChangeYear={setSelectedYear}
          isCompareMode={isCompareMode}
          onToggleCompare={setIsCompareMode}
          compareYearA={compareYearA}
          onChangeCompareYearA={setCompareYearA}
          compareYearB={compareYearB}
          onChangeCompareYearB={setCompareYearB}
          isChangeHighlightActive={isChangeHighlightActive}
          onToggleChangeHighlight={setIsChangeHighlightActive}
          annualStats={annualStats}
          metadata={metadata}
          onOpenMetadataModal={() => setIsMetadataModalOpen(true)}
          isOpenMobile={isSidebarMobileOpen}
          onCloseMobile={() => setIsSidebarMobileOpen(false)}
        />

        {/* Center / Right Viewport: Map & Stats Drawer */}
        <main className="flex-1 flex flex-col min-w-0 h-full relative">
          {/* Map Area */}
          <div className="flex-1 relative">
            <ForestMap
              municipalitiesGeoJSON={municipalitiesGeoJSON}
              stateGeoJSON={stateGeoJSON}
              selectedMunicipalityCode={selectedCode}
              selectedMunicipality={selectedMunicipality}
              onSelectMunicipality={handleSelectMunicipality}
              activeIndicator={activeIndicator}
              selectedYear={selectedYear}
              activeRasterLayer={activeRasterLayer}
              compareRasterLayerA={compareRasterLayerA}
              compareRasterLayerB={compareRasterLayerB}
              isChangeHighlightActive={isChangeHighlightActive}
              municipalChanges={municipalChanges}
              legendClasses={metadata?.legend_classes || []}
              layerError={layerError}
              onRetryLayer={() => setLayerReloadTick((prev) => prev + 1)}
              isCompareMode={isCompareMode}
              compareYearA={compareYearA}
              compareYearB={compareYearB}
            />
          </div>

          {/* Bottom Forest Stats Panel */}
          <ForestStatsPanel
            selectedMunicipality={selectedMunicipality}
            selectedYear={selectedYear}
            activeIndicator={activeIndicator}
            annualStats={annualStats}
            lossStats={lossStats}
            transitionStats={transitionStats}
            legendClasses={metadata?.legend_classes || []}
            isCompareMode={isCompareMode}
            compareYearA={compareYearA}
            compareYearB={compareYearB}
            onChangeCompareYears={(a, b) => {
              setCompareYearA(a);
              setCompareYearB(b);
            }}
            isExpanded={isStatsExpanded}
            onToggleExpand={() => setIsStatsExpanded((prev) => !prev)}
            onRetryStats={() => setStatsReloadTick((prev) => prev + 1)}
            onOpenMetadataModal={() => setIsMetadataModalOpen(true)}
            onChangeYear={setSelectedYear}
            onSelectMunicipality={handleSelectMunicipality}
            onSwitchToLandCover={() => setActiveIndicator('land_cover')}
          />
        </main>
      </div>

      {/* 3. Metadata & Scientific Sources Modal */}
      <SourceMetadataModal
        isOpen={isMetadataModalOpen}
        onClose={() => setIsMetadataModalOpen(false)}
        metadata={metadata}
      />
    </div>
  );
};
export default ForestViewerPage;
