import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ViewerHeader } from '../components/ViewerHeader';
import { ViewerSidebar } from '../components/ViewerSidebar';
import { ForestMap } from '../components/ForestMap';
import { ForestStatsPanel } from '../components/ForestStatsPanel';
import { ForestHistogramsView } from '../components/ForestHistogramsView';
import { ForestFiresView } from '../components/ForestFiresView';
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
  fetchFireLossStats,
  fetchMunicipalFireSummary,
  fetchActiveFires,
  fetchFireWeather,
} from '../services/forestApi';
import type {
  ForestMetadata,
  RegionSummary,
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

interface ForestViewerPageProps {
  initialView?: 'map' | 'histograms' | 'fires';
}

export const ForestViewerPage: React.FC<ForestViewerPageProps> = ({ initialView }) => {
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
    const validInd: 'land_cover' | 'tree_cover_loss' | 'fire_loss' =
      rawInd === 'fire_loss'
        ? 'fire_loss'
        : rawInd === 'tree_cover_loss'
        ? 'tree_cover_loss'
        : 'land_cover';
    const indSanitized =
      !!rawInd && rawInd !== 'land_cover' && rawInd !== 'tree_cover_loss' && rawInd !== 'fire_loss';

    const rawCompare = searchParams.get('compare');
    const compareActive = rawCompare === '1' || rawCompare === 'true';
    const yrA = parseValidYear(searchParams.get('yearA'), MIN_MVP_YEAR);
    const yrB = parseValidYear(searchParams.get('yearB'), MAX_MVP_YEAR);
    let finalYearA = yrA.year;
    let finalYearB = yrB.year;
    let compareOrderSanitized = false;
    if (finalYearA === finalYearB) {
      finalYearA = MIN_MVP_YEAR;
      finalYearB = MAX_MVP_YEAR;
      compareOrderSanitized = true;
    } else if (finalYearA > finalYearB) {
      const tmp = finalYearA;
      finalYearA = finalYearB;
      finalYearB = tmp;
      compareOrderSanitized = true;
    }
    const rawChanges = searchParams.get('changes');
    const changesActive = (rawChanges === '1' || rawChanges === 'true') && validInd === 'land_cover';
    const statsExpanded = searchParams.get('stats') === 'expanded';
    const rawView = searchParams.get('view');
    const resolvedView: 'map' | 'histograms' | 'fires' =
      rawView === 'fires' || rawView === 'incendios'
        ? 'fires'
        : rawView === 'histograms' || rawView === 'charts'
        ? 'histograms'
        : rawView === 'map'
        ? 'map'
        : initialView === 'fires'
        ? 'fires'
        : initialView === 'histograms'
        ? 'histograms'
        : 'map';

    const rawFirmsWin = searchParams.get('firms');
    const firmsWindow: '24h' | '48h' | '7d' =
      rawFirmsWin === '24h' || rawFirmsWin === '48h' || rawFirmsWin === '7d' ? rawFirmsWin : '7d';

    return {
      region: reg.code,
      year: yr.year,
      indicator: validInd,
      view: resolvedView,
      firmsWindow,
      compare: compareActive,
      yearA: finalYearA,
      yearB: finalYearB,
      changesActive,
      statsExpanded,
      wasSanitized:
        reg.sanitized ||
        yr.sanitized ||
        indSanitized ||
        yrA.sanitized ||
        yrB.sanitized ||
        compareOrderSanitized,
    };
    // Hydrate once on mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const [selectedCode, setSelectedCode] = useState<string>(initialHydration.region);
  const [activeIndicator, setActiveIndicator] = useState<'land_cover' | 'tree_cover_loss' | 'fire_loss'>(
    initialHydration.indicator
  );
  const [activeView, setActiveView] = useState<'map' | 'histograms' | 'fires'>(initialHydration.view);
  const [selectedYear, setSelectedYear] = useState<number>(initialHydration.year);
  const [activeFirmsWindow, setActiveFirmsWindow] = useState<'24h' | '48h' | '7d'>(initialHydration.firmsWindow);

  // Compare mode & Change highlight (HU-VIS-10, HU-VIS-11, HU-VIS-12)
  const [isCompareMode, setIsCompareMode] = useState<boolean>(initialHydration.compare);
  const [compareYearA, setCompareYearA] = useState<number>(initialHydration.yearA);
  const [compareYearB, setCompareYearB] = useState<number>(initialHydration.yearB);
  const [isChangeHighlightActive, setIsChangeHighlightActive] = useState<boolean>(initialHydration.changesActive);
  const [changeDiffFilter, setChangeDiffFilter] = useState<'all' | 'loss' | 'gain'>('all');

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
  const [transitionRasterLayer, setTransitionRasterLayer] = useState<LayerSpec | null>(null);
  const [layerError, setLayerError] = useState<string | null>(null);
  const [compareLayerError, setCompareLayerError] = useState<string | null>(null);
  const [isLoadingData, setIsLoadingData] = useState<boolean>(true);
  const [isLoadingStats, setIsLoadingStats] = useState<boolean>(true);
  const [statsReloadTick, setStatsReloadTick] = useState<number>(0);
  const [layerReloadTick, setLayerReloadTick] = useState<number>(0);
  const [resetViewTick, setResetViewTick] = useState<number>(0);

  // Wildfire Intelligence View State (UMD/GLAD v1.13 + NASA FIRMS + Open-Meteo)
  const [fireLossStats, setFireLossStats] = useState<FireLossStatsResponse | null>(null);
  const [fireRasterLayer, setFireRasterLayer] = useState<LayerSpec | null>(null);
  const [fireRasterLayerError, setFireRasterLayerError] = useState<string | null>(null);
  const [municipalFireSummary, setMunicipalFireSummary] = useState<MunicipalFireSummaryResponse | null>(null);
  const [activeFires, setActiveFires] = useState<ActiveFiresResponse | null>(null);
  const [fireWeather, setFireWeather] = useState<FireWeatherResponse | null>(null);
  const [isLoadingFires, setIsLoadingFires] = useState<boolean>(false);
  const [fireReloadTick, setFireReloadTick] = useState<number>(0);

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
    if (activeView === 'histograms') {
      params.set('view', 'histograms');
      if (compareYearA !== MIN_MVP_YEAR || compareYearB !== MAX_MVP_YEAR) {
        params.set('yearA', compareYearA.toString());
        params.set('yearB', compareYearB.toString());
      }
    } else if (activeView === 'fires') {
      params.set('view', 'fires');
      if (activeFirmsWindow !== '7d') {
        params.set('firms', activeFirmsWindow);
      }
      if (compareYearA !== MIN_MVP_YEAR || compareYearB !== MAX_MVP_YEAR) {
        params.set('yearA', compareYearA.toString());
        params.set('yearB', compareYearB.toString());
      }
    }
    if (isCompareMode) {
      params.set('compare', '1');
      params.set('yearA', compareYearA.toString());
      params.set('yearB', compareYearB.toString());
    }
    if (isChangeHighlightActive && activeIndicator === 'land_cover') {
      params.set('changes', '1');
    }
    if (isStatsExpanded) {
      params.set('stats', 'expanded');
    }
    setSearchParams(params, { replace: true });
  }, [
    selectedCode,
    selectedYear,
    activeIndicator,
    activeView,
    activeFirmsWindow,
    isCompareMode,
    compareYearA,
    compareYearB,
    isChangeHighlightActive,
    isStatsExpanded,
    setSearchParams,
  ]);

  // Load stats when region changes or user retries (with AbortController to avoid stale flashes)
  useEffect(() => {
    if (!selectedCode) return;
    const controller = new AbortController();
    let isMounted = true;

    async function loadStats() {
      setIsLoadingStats(true);
      try {
        const [annual, loss, fireLoss] = await Promise.all([
          fetchAnnualStats(selectedCode, MIN_MVP_YEAR, MAX_MVP_YEAR, controller.signal),
          fetchLossStats(selectedCode, MIN_MVP_YEAR, MAX_MVP_YEAR, controller.signal),
          fetchFireLossStats(selectedCode, MIN_MVP_YEAR, MAX_MVP_YEAR, controller.signal),
        ]);
        if (isMounted) {
          setAnnualStats(annual);
          setLossStats(loss);
          setFireLossStats(fireLoss);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        console.warn('Error loading stats', err);
      } finally {
        if (isMounted) setIsLoadingStats(false);
      }
    }

    loadStats();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [selectedCode, statsReloadTick]);

  // Load region-scoped live thermal anomalies & surface meteorology when wildfire view is active
  useEffect(() => {
    if (activeView !== 'fires' || !selectedCode) return;
    const controller = new AbortController();
    let isMounted = true;

    async function loadRegionFireData() {
      setIsLoadingFires(true);
      try {
        const [fActive, fWeather] = await Promise.all([
          fetchActiveFires(activeFirmsWindow, selectedCode, controller.signal),
          fetchFireWeather(selectedCode, controller.signal),
        ]);
        if (isMounted) {
          setActiveFires(fActive);
          setFireWeather(fWeather);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        console.warn('Error loading wildfire telemetry', err);
      } finally {
        if (isMounted) setIsLoadingFires(false);
      }
    }

    loadRegionFireData();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [activeView, selectedCode, activeFirmsWindow, fireReloadTick]);

  useEffect(() => {
    if (activeView !== 'fires') return;
    const controller = new AbortController();
    let isMounted = true;

    async function loadFireRasterLayer() {
      setFireRasterLayer(null);
      setFireRasterLayerError(null);
      try {
        const layers = await fetchLayers(selectedYear, {
          indicator: 'fire_loss',
          signal: controller.signal,
        });
        if (isMounted) {
          const fireLayer = layers.find((item) => item.indicator === 'fire_loss') || null;
          if (!fireLayer) throw new Error('El servicio no devolvió la capa raster de incendios.');
          setFireRasterLayer(fireLayer);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        console.warn('Error loading wildfire raster layer', err);
        if (isMounted) {
          setFireRasterLayer(null);
          setFireRasterLayerError(err instanceof Error ? err.message : 'Error desconocido.');
        }
      }
    }

    loadFireRasterLayer();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [activeView, selectedYear, fireReloadTick]);

  // Load 125-municipality fire pressure choropleth summary when wildfire view or period range changes
  useEffect(() => {
    if (activeView !== 'fires') return;
    const fromYr = Math.min(compareYearA, compareYearB);
    const toYr = Math.max(compareYearA, compareYearB);
    const safeFromYr = Math.max(MIN_MVP_YEAR, Math.min(MAX_MVP_YEAR - 1, fromYr));
    const safeToYr = Math.max(safeFromYr + 1, Math.min(MAX_MVP_YEAR, toYr));
    const controller = new AbortController();
    let isMounted = true;

    async function loadMunicipalFires() {
      try {
        const summary = await fetchMunicipalFireSummary(safeFromYr, safeToYr, controller.signal);
        if (isMounted) setMunicipalFireSummary(summary);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      }
    }

    loadMunicipalFires();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [activeView, compareYearA, compareYearB, fireReloadTick]);

  // Load transition matrix for selected region and year pair (HU-VIS-12)
  useEffect(() => {
    const controller = new AbortController();
    let isMounted = true;
    async function loadTransitions() {
      if (!selectedCode || compareYearA >= compareYearB) {
        setTransitionStats(null);
        return;
      }
      try {
        const trans = await fetchTransitionStats(selectedCode, compareYearA, compareYearB, controller.signal);
        if (isMounted) setTransitionStats(trans);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        console.warn('Error loading transitions', err);
      }
    }
    loadTransitions();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [selectedCode, compareYearA, compareYearB, statsReloadTick]);

  // Prefetch municipal change choropleth + pixel-level transition raster layer (HU-VIS-11)
  useEffect(() => {
    const controller = new AbortController();
    let isMounted = true;
    async function loadMunicipalChanges() {
      const fromYr = Math.min(compareYearA, compareYearB);
      const toYr = Math.max(compareYearA, compareYearB);
      if (fromYr >= toYr) {
        setMunicipalChanges(null);
        setTransitionRasterLayer(null);
        return;
      }
      try {
        const changes = await fetchMunicipalChanges(fromYr, toYr, controller.signal);
        if (isMounted) setMunicipalChanges(changes);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      }
    }
    loadMunicipalChanges();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [compareYearA, compareYearB, statsReloadTick]);

  // Load pixel-level MapBiomas transitions raster when change highlight is active (HU-VIS-11)
  useEffect(() => {
    const fromYr = Math.min(compareYearA, compareYearB);
    const toYr = Math.max(compareYearA, compareYearB);
    if (!isChangeHighlightActive || activeIndicator !== 'land_cover' || fromYr >= toYr) {
      setTransitionRasterLayer(null);
      return;
    }
    const controller = new AbortController();
    let isMounted = true;
    async function loadTransitionRaster() {
      try {
        const layers = await fetchLayers(toYr, {
          indicator: 'transitions',
          pairYear: fromYr,
          diffFilter: changeDiffFilter,
          signal: controller.signal,
        });
        if (!isMounted) return;
        const matched = layers.find((l) => l.indicator === 'transitions' || l.indicator === 'transition') || null;
        setTransitionRasterLayer(matched);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        if (isMounted) setTransitionRasterLayer(null);
      }
    }
    loadTransitionRaster();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [isChangeHighlightActive, activeIndicator, compareYearA, compareYearB, changeDiffFilter, layerReloadTick]);

  // Load active raster layer when year or indicator changes or user retries (strict RN-05 isolation)
  useEffect(() => {
    const controller = new AbortController();
    let isMounted = true;
    async function loadLayer() {
      try {
        setLayerError(null);
        const layers = await fetchLayers(selectedYear, {
          indicator: activeIndicator,
          signal: controller.signal,
        });
        if (!isMounted) return;
        const matched = layers.find((l) => l.indicator === activeIndicator) || null;
        if (!matched) {
          setActiveRasterLayer(null);
          setLayerError('No se pudo obtener la especificación de la capa satelital solicitada.');
          return;
        }
        setActiveRasterLayer(matched);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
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
      controller.abort();
    };
  }, [selectedYear, activeIndicator, layerReloadTick]);

  // Load synchronized Year A and Year B raster layers when compare mode is active (HU-VIS-10 / HU-VIS-19)
  useEffect(() => {
    if (!isCompareMode) {
      setCompareRasterLayerA(null);
      setCompareRasterLayerB(null);
      setCompareLayerError(null);
      return;
    }
    const controller = new AbortController();
    let isMounted = true;
    async function loadCompareLayers() {
      setCompareLayerError(null);
      const [resA, resB] = await Promise.allSettled([
        fetchLayers(compareYearA, { indicator: activeIndicator, signal: controller.signal }),
        fetchLayers(compareYearB, { indicator: activeIndicator, signal: controller.signal }),
      ]);
      if (!isMounted) return;

      const matchedA =
        resA.status === 'fulfilled'
          ? resA.value.find((l) => l.indicator === activeIndicator) || null
          : {
              id: `${activeIndicator}_${compareYearA}`,
              indicator: activeIndicator,
              name: `${activeIndicator} ${compareYearA}`,
              year: compareYearA,
              tile_strategy: 'xyz',
              tile_url_template: null,
              status: 'unavailable' as const,
              legend: [],
            };
      const matchedB =
        resB.status === 'fulfilled'
          ? resB.value.find((l) => l.indicator === activeIndicator) || null
          : {
              id: `${activeIndicator}_${compareYearB}`,
              indicator: activeIndicator,
              name: `${activeIndicator} ${compareYearB}`,
              year: compareYearB,
              tile_strategy: 'xyz',
              tile_url_template: null,
              status: 'unavailable' as const,
              legend: [],
            };

      setCompareRasterLayerA(matchedA);
      setCompareRasterLayerB(matchedB);

      if (resA.status === 'rejected' || resB.status === 'rejected') {
        setCompareLayerError('No fue posible cargar una o ambas capas del modo comparativo.');
      }
    }
    loadCompareLayers();
    return () => {
      isMounted = false;
      controller.abort();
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

  const handleResetStateView = useCallback(() => {
    setSelectedCode('15');
    setResetViewTick((prev) => prev + 1);
    setIsSidebarMobileOpen(false);
  }, []);

  const handleChangeIndicator = useCallback((ind: 'land_cover' | 'tree_cover_loss' | 'fire_loss') => {
    setActiveIndicator(ind);
    if (ind !== 'land_cover') {
      setIsChangeHighlightActive(false);
    }
  }, []);

  const handleOpenYearOnMap = useCallback(
    (year: number, indicator?: 'land_cover' | 'tree_cover_loss' | 'fire_loss') => {
      setSelectedYear(year);
      if (indicator) {
        setActiveIndicator(indicator);
        if (indicator !== 'land_cover') {
          setIsChangeHighlightActive(false);
        }
      }
      setIsCompareMode(false);
      setActiveView('map');
    },
    []
  );

  const isHansenReady = lossStats?.data_status === 'ready';
  const isHansenUnavailable = lossStats?.data_status === 'unavailable';
  const isFireLossReady = fireLossStats?.data_status === 'ready';

  return (
    <div className="flex flex-col h-screen w-full overflow-hidden bg-[#F4F1EA] text-[#1B2A24] font-['Plus_Jakarta_Sans',sans-serif]">
      {/* 1. Slim Precision Top Navbar */}
      <ViewerHeader
        onToggleSidebarMobile={() => setIsSidebarMobileOpen((prev) => !prev)}
        isSidebarOpen={isSidebarMobileOpen}
        onOpenMetadataModal={() => setIsMetadataModalOpen(true)}
        selectedMuniName={selectedMunicipality?.name || 'Estado de México'}
        selectedMuniCode={selectedMunicipality?.inegi_code || selectedCode}
        onResetStateView={handleResetStateView}
        activeView={activeView}
        onChangeView={setActiveView}
      />
      {isLoadingData && (
        <div className="h-0.5 w-full bg-[#D9D1B8] overflow-hidden shrink-0">
          <div className="w-1/2 h-full bg-[#E0643A] animate-pulse" />
        </div>
      )}
      {urlSanitizedNotice && (
        <div className="bg-[#EAE4D3] border-b border-[#6B8B78]/20 px-4 py-1 text-xs text-[#355044] flex items-center justify-between shrink-0">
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

      {/* 2. Map-First Full-Bleed Workspace (Floating Collapsible Controls + Edge-to-Edge Map + Slim Bottom Strip) */}
      <div className="flex flex-1 overflow-hidden relative">
        {/* Mobile backdrop (desktop keeps map interactive alongside floating drawer) */}
        {isSidebarMobileOpen && (
          <div
            className="fixed inset-0 z-20 bg-black/50 backdrop-blur-xs sm:hidden"
            onClick={() => setIsSidebarMobileOpen(false)}
          />
        )}

        {/* Collapsible Floating Left Control Drawer */}
        <ViewerSidebar
          municipalities={municipalities}
          selectedCode={selectedCode}
          onSelectMunicipality={handleSelectMunicipality}
          activeIndicator={activeIndicator}
          onChangeIndicator={handleChangeIndicator}
          isHansenReady={isHansenReady}
          isHansenUnavailable={isHansenUnavailable}
          isFireLossReady={isFireLossReady}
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

        {/* Full-Width Map Viewport OR Dedicated Histograms / Wildfires Analytics View */}
        <main className="flex-1 flex flex-col min-w-0 h-full relative">
          {activeView === 'fires' ? (
            <ForestFiresView
              selectedMunicipality={selectedMunicipality}
              municipalities={municipalities}
              municipalitiesGeoJSON={municipalitiesGeoJSON}
              stateGeoJSON={stateGeoJSON}
              fireMap={
                <ForestMap
                  municipalitiesGeoJSON={municipalitiesGeoJSON}
                  stateGeoJSON={stateGeoJSON}
                  selectedMunicipalityCode={selectedCode}
                  selectedMunicipality={selectedMunicipality}
                  onSelectMunicipality={handleSelectMunicipality}
                  activeIndicator="fire_loss"
                  selectedYear={selectedYear}
                  onChangeYear={setSelectedYear}
                  activeRasterLayer={fireRasterLayer}
                  annualStats={annualStats}
                  lossStats={lossStats}
                  fireLossStats={fireLossStats}
                  legendClasses={metadata?.legend_classes || []}
                  layerError={fireRasterLayerError}
                  onRetryLayer={() => setFireReloadTick((prev) => prev + 1)}
                  resetViewTick={resetViewTick}
                  isCompareMode={false}
                  compareYearA={compareYearA}
                  compareYearB={compareYearB}
                  isSidebarOpen={isSidebarMobileOpen}
                />
              }
              selectedYear={selectedYear}
              rangeFrom={Math.min(compareYearA, compareYearB)}
              rangeTo={Math.max(compareYearA, compareYearB)}
              activeWindow={activeFirmsWindow}
              onChangeRange={(fromYr, toYr) => {
                setCompareYearA(fromYr);
                setCompareYearB(toYr);
              }}
              onChangeActiveWindow={setActiveFirmsWindow}
              onSelectMunicipality={handleSelectMunicipality}
              onSelectYear={setSelectedYear}
              onOpenYearOnMap={handleOpenYearOnMap}
              onOpenMetadataModal={() => setIsMetadataModalOpen(true)}
              onRetryFireData={() => {
                setStatsReloadTick((prev) => prev + 1);
                setFireReloadTick((prev) => prev + 1);
              }}
              fireLossStats={fireLossStats}
              fireRasterLayer={fireRasterLayer}
              municipalFireSummary={municipalFireSummary}
              activeFires={activeFires}
              fireWeather={fireWeather}
              annualStats={annualStats}
              isLoadingFires={isLoadingFires}
            />
          ) : activeView === 'histograms' ? (
            <ForestHistogramsView
              selectedMunicipality={selectedMunicipality}
              municipalities={municipalities}
              selectedYear={selectedYear}
              rangeFrom={Math.min(compareYearA, compareYearB)}
              rangeTo={Math.max(compareYearA, compareYearB)}
              onChangeRange={(fromYr, toYr) => {
                setCompareYearA(fromYr);
                setCompareYearB(toYr);
              }}
              onSelectMunicipality={handleSelectMunicipality}
              onSelectYear={setSelectedYear}
              onOpenYearOnMap={handleOpenYearOnMap}
              onOpenMetadataModal={() => setIsMetadataModalOpen(true)}
              onRetryStats={() => setStatsReloadTick((prev) => prev + 1)}
              annualStats={annualStats}
              lossStats={lossStats}
              municipalChanges={municipalChanges}
              legendClasses={metadata?.legend_classes || []}
              isLoadingStats={isLoadingStats}
            />
          ) : (
            <>
              {/* Map Area */}
              <div className="flex-1 relative min-h-0">
                <ForestMap
                  municipalitiesGeoJSON={municipalitiesGeoJSON}
                  stateGeoJSON={stateGeoJSON}
                  selectedMunicipalityCode={selectedCode}
                  selectedMunicipality={selectedMunicipality}
                  onSelectMunicipality={handleSelectMunicipality}
                  activeIndicator={activeIndicator}
                  selectedYear={selectedYear}
                  onChangeYear={setSelectedYear}
                  activeRasterLayer={activeRasterLayer}
                  compareRasterLayerA={compareRasterLayerA}
                  compareRasterLayerB={compareRasterLayerB}
                  transitionRasterLayer={transitionRasterLayer}
                  isChangeHighlightActive={isChangeHighlightActive && activeIndicator === 'land_cover'}
                  onToggleChangeHighlight={setIsChangeHighlightActive}
                  changeDiffFilter={changeDiffFilter}
                  onChangeDiffFilter={setChangeDiffFilter}
                  municipalChanges={municipalChanges}
                  transitionStats={transitionStats}
                  annualStats={annualStats}
                  lossStats={lossStats}
                  fireLossStats={fireLossStats}
                  legendClasses={metadata?.legend_classes || []}
                  layerError={isCompareMode ? compareLayerError : layerError}
                  onRetryLayer={() => setLayerReloadTick((prev) => prev + 1)}
                  resetViewTick={resetViewTick}
                  isCompareMode={isCompareMode}
                  onToggleCompare={setIsCompareMode}
                  compareYearA={compareYearA}
                  compareYearB={compareYearB}
                  isSidebarOpen={isSidebarMobileOpen}
                />
              </div>

              {/* Bottom Forest Stats Panel */}
              <ForestStatsPanel
                selectedMunicipality={selectedMunicipality}
                selectedYear={selectedYear}
                activeIndicator={activeIndicator}
                annualStats={annualStats}
                lossStats={lossStats}
                fireLossStats={fireLossStats}
                transitionStats={transitionStats}
                legendClasses={metadata?.legend_classes || []}
                isLoadingStats={isLoadingStats}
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
                onSwitchToLandCover={() => handleChangeIndicator('land_cover')}
                onOpenHistograms={() => setActiveView('histograms')}
                onOpenFires={() => setActiveView('fires')}
              />
            </>
          )}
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
