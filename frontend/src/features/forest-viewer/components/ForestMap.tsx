import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as maplibregl from 'maplibre-gl';
import type {
  Map as MapLibreMap,
  LngLatBoundsLike,
  MapLayerMouseEvent,
  GeoJSONSource,
  StyleSpecification,
} from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import {
  RotateCcw,
  Moon,
  Sun,
  Globe,
  Eye,
  AlertTriangle,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  ChevronsLeftRight,
  SplitSquareHorizontal,
} from 'lucide-react';
import type {
  RegionSummary,
  BasemapMode,
  LayerSpec,
  LegendClass,
  MunicipalChangeMapResponse,
  TransitionStatsResponse,
  AnnualStatsResponse,
  LossStatsResponse,
  FireLossStatsResponse,
} from '../types/forest';
import { InteractiveLegend } from './InteractiveLegend';

// Explicitly register worker for Vite bundler
maplibregl.setWorkerUrl(maplibreWorkerUrl);

interface ForestMapProps {
  municipalitiesGeoJSON: GeoJSON.FeatureCollection | null;
  stateGeoJSON: GeoJSON.FeatureCollection | null;
  selectedMunicipalityCode: string | null;
  selectedMunicipality: RegionSummary | null;
  onSelectMunicipality: (code: string) => void;
  activeIndicator: 'land_cover' | 'tree_cover_loss' | 'fire_loss';
  selectedYear: number;
  onChangeYear?: (year: number) => void;
  activeRasterLayer?: LayerSpec | null;
  compareRasterLayerA?: LayerSpec | null;
  compareRasterLayerB?: LayerSpec | null;
  transitionRasterLayer?: LayerSpec | null;
  isChangeHighlightActive?: boolean;
  onToggleChangeHighlight?: (active: boolean) => void;
  changeDiffFilter?: 'all' | 'loss' | 'gain';
  onChangeDiffFilter?: (filter: 'all' | 'loss' | 'gain') => void;
  municipalChanges?: MunicipalChangeMapResponse | null;
  transitionStats?: TransitionStatsResponse | null;
  annualStats?: AnnualStatsResponse | null;
  lossStats?: LossStatsResponse | null;
  fireLossStats?: FireLossStatsResponse | null;
  legendClasses?: LegendClass[];
  layerError?: string | null;
  onRetryLayer?: () => void;
  resetViewTick?: number;
  isCompareMode: boolean;
  onToggleCompare?: (active: boolean) => void;
  compareYearA: number;
  compareYearB: number;
  isSidebarOpen?: boolean;
}

// Bounding box for entire Estado de México
const EDOMEX_BBOX: [number, number, number, number] = [-100.6131, 18.3669, -98.5969, 20.2859];
const EDOMEX_FALLBACK_MAX_BOUNDS: [[number, number], [number, number]] = [
  [-102.2, 17.8],
  [-97.0, 20.85],
];

const MASK_OUTER_RING: GeoJSON.Position[] = [
  [-118, 8],
  [-82, 8],
  [-82, 34],
  [-118, 34],
  [-118, 8],
];

const BASEMAP_MASK_COLORS: Record<BasemapMode, string> = {
  carto_dark: '#16251E',
  carto_positron: '#EDEAE0',
  satellite: '#0F1A15',
};

function ringSignedArea(ring: GeoJSON.Position[]): number {
  let area = 0;
  for (let i = 0; i < ring.length - 1; i += 1) {
    area += (ring[i + 1][0] - ring[i][0]) * (ring[i + 1][1] + ring[i][1]);
  }
  return area;
}

function ensureClockwise(ring: GeoJSON.Position[]): GeoJSON.Position[] {
  // Positive shoelace value means clockwise in lon/lat; reverse if counter-clockwise
  return ringSignedArea(ring) < 0 ? [...ring].reverse() : ring;
}

function buildOutsideMaskGeoJSON(stateGeoJSON: GeoJSON.FeatureCollection): GeoJSON.FeatureCollection {
  const outerRings: GeoJSON.Position[][] = [];
  const enclaveFeatures: GeoJSON.Feature<GeoJSON.Polygon>[] = [];

  for (const feature of stateGeoJSON.features) {
    const geom = feature.geometry;
    if (!geom) continue;
    if (geom.type === 'Polygon' && geom.coordinates.length > 0) {
      outerRings.push(ensureClockwise(geom.coordinates[0]));
      for (let i = 1; i < geom.coordinates.length; i += 1) {
        enclaveFeatures.push({
          type: 'Feature',
          properties: { role: 'enclave-mask' },
          geometry: { type: 'Polygon', coordinates: [geom.coordinates[i]] },
        });
      }
    } else if (geom.type === 'MultiPolygon') {
      for (const poly of geom.coordinates) {
        if (poly.length > 0) {
          outerRings.push(ensureClockwise(poly[0]));
          for (let i = 1; i < poly.length; i += 1) {
            enclaveFeatures.push({
              type: 'Feature',
              properties: { role: 'enclave-mask' },
              geometry: { type: 'Polygon', coordinates: [poly[i]] },
            });
          }
        }
      }
    }
  }

  const features: GeoJSON.Feature<GeoJSON.Polygon>[] = [];
  if (outerRings.length > 0) {
    features.push({
      type: 'Feature',
      properties: { role: 'outside-mask' },
      geometry: {
        type: 'Polygon',
        coordinates: [MASK_OUTER_RING, ...outerRings],
      },
    });
  }
  features.push(...enclaveFeatures);

  return {
    type: 'FeatureCollection',
    features,
  };
}

const BASEMAP_STYLES: Record<BasemapMode, StyleSpecification> = {
  carto_dark: {
    version: 8,
    sources: {
      'dark-base': {
        type: 'raster',
        tiles: [
          'https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}',
        ],
        tileSize: 256,
        attribution: 'Esri, HERE, Garmin, © OpenStreetMap contributors',
      },
    },
    layers: [
      {
        id: 'dark-base-layer',
        type: 'raster',
        source: 'dark-base',
        minzoom: 0,
        maxzoom: 20,
      },
    ],
  },
  carto_positron: {
    version: 8,
    sources: {
      'light-base': {
        type: 'raster',
        tiles: [
          'https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
        ],
        tileSize: 256,
        attribution: 'Esri, HERE, Garmin, © OpenStreetMap contributors',
      },
    },
    layers: [
      {
        id: 'light-base-layer',
        type: 'raster',
        source: 'light-base',
        minzoom: 0,
        maxzoom: 20,
      },
    ],
  },
  satellite: {
    version: 8,
    sources: {
      'esri-satellite': {
        type: 'raster',
        tiles: [
          'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        ],
        tileSize: 256,
        attribution: 'Esri, Maxar, Earthstar Geographics',
      },
    },
    layers: [
      {
        id: 'esri-satellite-layer',
        type: 'raster',
        source: 'esri-satellite',
        minzoom: 0,
        maxzoom: 19,
      },
    ],
  },
};

const BASEMAP_LAYER_IDS: Record<BasemapMode, string> = {
  carto_dark: 'carto-dark-layer',
  carto_positron: 'carto-positron-layer',
  satellite: 'esri-satellite-layer',
};

function buildMunicipalFillPaint(
  selectedMunicipalityCode: string | null,
  isRasterReady: boolean,
  isDimmedDiffMode: boolean,
  basemapMode: BasemapMode
): {
  fillColor: maplibregl.ExpressionSpecification;
  fillOpacity: maplibregl.ExpressionSpecification;
} {
  if (isDimmedDiffMode) {
    const veilColor = basemapMode === 'carto_positron' ? '#EAE4D3' : '#0F1A15';
    return {
      fillColor: [
        'case',
        ['boolean', ['feature-state', 'hover'], false],
        '#34d399',
        veilColor,
      ] as maplibregl.ExpressionSpecification,
      fillOpacity: [
        'case',
        ['boolean', ['feature-state', 'hover'], false],
        0.18,
        basemapMode === 'carto_positron' ? 0.42 : 0.36,
      ] as maplibregl.ExpressionSpecification,
    };
  }

  return {
    fillColor: [
      'case',
      ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
      '#10b981',
      ['boolean', ['feature-state', 'hover'], false],
      '#059669',
      '#1e293b',
    ] as maplibregl.ExpressionSpecification,
    fillOpacity: (isRasterReady
      ? ['case', ['boolean', ['feature-state', 'hover'], false], 0.22, 0.0]
      : [
          'case',
          ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
          0.45,
          ['boolean', ['feature-state', 'hover'], false],
          0.35,
          0.12,
        ]) as maplibregl.ExpressionSpecification,
  };
}

function syncMapSourcesAndLayers(
  map: MapLibreMap,
  municipalitiesGeoJSON: GeoJSON.FeatureCollection,
  stateGeoJSON: GeoJSON.FeatureCollection | null,
  selectedMunicipalityCode: string | null,
  rasterLayer: LayerSpec | null | undefined,
  opacity: number,
  isDimmedDiffMode: boolean,
  isAttenuatedContextRaster: boolean,
  basemapMode: BasemapMode
) {
  if (!map.isStyleLoaded()) return;

  const RASTER_SRC = 'mapbiomas-raster';
  const RASTER_LYR = 'mapbiomas-raster-layer';
  const MASK_SRC = 'edomex-outside-mask-source';
  const MASK_LYR = 'edomex-outside-mask';
  const isRasterReady = rasterLayer?.status === 'ready' && !!rasterLayer?.tile_url_template;
  const isPixelDiffLayer = isRasterReady && rasterLayer?.indicator === 'transitions';
  const isCrispPixelLayer =
    isPixelDiffLayer ||
    (isRasterReady &&
      (rasterLayer?.indicator === 'fire_loss' || rasterLayer?.indicator === 'tree_cover_loss'));

  // Attenuate basemap to calm grayscale when inspecting high-contrast pixel differences
  const basemapLayerId = BASEMAP_LAYER_IDS[basemapMode];
  if (basemapLayerId && map.getLayer(basemapLayerId)) {
    map.setPaintProperty(basemapLayerId, 'raster-saturation', isDimmedDiffMode ? -0.9 : 0);
    map.setPaintProperty(basemapLayerId, 'raster-contrast', isDimmedDiffMode ? -0.15 : 0);
    map.setPaintProperty(
      basemapLayerId,
      'raster-brightness-max',
      isDimmedDiffMode ? (basemapMode === 'carto_positron' ? 0.86 : 0.48) : 1.0
    );
  }

  if (isRasterReady && rasterLayer?.tile_url_template) {
    if (!map.getSource(RASTER_SRC)) {
      map.addSource(RASTER_SRC, {
        type: 'raster',
        tiles: [rasterLayer.tile_url_template],
        tileSize: 256,
        attribution: 'MapBiomas México Colección 1.0 (CC BY 4.0)',
      });
    }
  }

  if (!map.getSource('municipalities')) {
    map.addSource('municipalities', {
      type: 'geojson',
      data: municipalitiesGeoJSON,
      generateId: true,
    });
  } else {
    (map.getSource('municipalities') as GeoJSONSource).setData(municipalitiesGeoJSON);
  }

  if (stateGeoJSON) {
    if (!map.getSource('state-boundary')) {
      map.addSource('state-boundary', {
        type: 'geojson',
        data: stateGeoJSON,
      });
    } else {
      (map.getSource('state-boundary') as GeoJSONSource).setData(stateGeoJSON);
    }

    const maskGeoJSON = buildOutsideMaskGeoJSON(stateGeoJSON);
    if (!map.getSource(MASK_SRC)) {
      map.addSource(MASK_SRC, {
        type: 'geojson',
        data: maskGeoJSON,
      });
    } else {
      (map.getSource(MASK_SRC) as GeoJSONSource).setData(maskGeoJSON);
    }
  }

  const effectiveRasterOpacity = isAttenuatedContextRaster ? Math.min(opacity, 0.48) : opacity;
  if (isRasterReady && map.getSource(RASTER_SRC) && !map.getLayer(RASTER_LYR)) {
    map.addLayer({
      id: RASTER_LYR,
      type: 'raster',
      source: RASTER_SRC,
      paint: {
        'raster-opacity': effectiveRasterOpacity,
        'raster-fade-duration': 200,
        'raster-saturation': isAttenuatedContextRaster ? -0.7 : 0,
        'raster-contrast': isPixelDiffLayer ? 0.12 : 0,
        'raster-resampling': isCrispPixelLayer ? 'nearest' : 'linear',
      },
    });
  } else if (map.getLayer(RASTER_LYR)) {
    map.setPaintProperty(RASTER_LYR, 'raster-opacity', effectiveRasterOpacity);
    map.setPaintProperty(RASTER_LYR, 'raster-saturation', isAttenuatedContextRaster ? -0.7 : 0);
    map.setPaintProperty(RASTER_LYR, 'raster-contrast', isPixelDiffLayer ? 0.12 : 0);
    map.setPaintProperty(RASTER_LYR, 'raster-resampling', isCrispPixelLayer ? 'nearest' : 'linear');
  }

  const { fillColor, fillOpacity } = buildMunicipalFillPaint(
    selectedMunicipalityCode,
    isRasterReady,
    isDimmedDiffMode,
    basemapMode
  );

  if (!map.getLayer('municipalities-fill')) {
    map.addLayer({
      id: 'municipalities-fill',
      type: 'fill',
      source: 'municipalities',
      paint: {
        'fill-color': fillColor,
        'fill-opacity': fillOpacity,
      },
    });
  } else {
    map.setPaintProperty('municipalities-fill', 'fill-color', fillColor);
    map.setPaintProperty('municipalities-fill', 'fill-opacity', fillOpacity);
  }

  const maskColor = BASEMAP_MASK_COLORS[basemapMode] || '#16251E';
  if (stateGeoJSON && map.getSource(MASK_SRC)) {
    if (!map.getLayer(MASK_LYR)) {
      map.addLayer({
        id: MASK_LYR,
        type: 'fill',
        source: MASK_SRC,
        paint: {
          'fill-color': maskColor,
          'fill-opacity': 1.0,
        },
      });
    } else {
      map.setPaintProperty(MASK_LYR, 'fill-color', maskColor);
    }
  }

  if (!map.getLayer('municipalities-borders')) {
    map.addLayer({
      id: 'municipalities-borders',
      type: 'line',
      source: 'municipalities',
      paint: {
        'line-color': [
          'case',
          ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
          '#34d399',
          '#475569',
        ],
        'line-width': [
          'case',
          ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
          3.0,
          1.2,
        ],
        'line-opacity': 0.85,
      },
    });
  }

  if (stateGeoJSON && !map.getLayer('state-outline')) {
    map.addLayer({
      id: 'state-outline',
      type: 'line',
      source: 'state-boundary',
      paint: {
        'line-color': '#10b981',
        'line-width': 2.5,
        'line-dasharray': [2, 1],
        'line-opacity': 0.9,
      },
    });
  }

  // Enforce z-order:
  // - Pixel diff mode: dimming veil (municipalities-fill) -> pixel diff raster ON TOP -> outside-mask -> borders -> state-outline
  // - Standard mode: raster -> municipalities-fill -> outside-mask -> borders -> state-outline
  if (map.getLayer(RASTER_LYR) && map.getLayer('municipalities-fill')) {
    if (isPixelDiffLayer) {
      map.moveLayer('municipalities-fill', RASTER_LYR);
    } else {
      map.moveLayer(RASTER_LYR, 'municipalities-fill');
    }
  }
  if (map.getLayer(MASK_LYR) && map.getLayer('municipalities-borders')) {
    map.moveLayer(MASK_LYR, 'municipalities-borders');
  }
  if (map.getLayer('state-outline')) {
    map.moveLayer('state-outline');
  }
}

export const ForestMap: React.FC<ForestMapProps> = ({
  municipalitiesGeoJSON,
  stateGeoJSON,
  selectedMunicipalityCode,
  selectedMunicipality,
  onSelectMunicipality,
  activeIndicator,
  selectedYear,
  onChangeYear,
  activeRasterLayer,
  compareRasterLayerA = null,
  compareRasterLayerB = null,
  transitionRasterLayer = null,
  isChangeHighlightActive = false,
  onToggleChangeHighlight,
  changeDiffFilter = 'all',
  onChangeDiffFilter,
  municipalChanges = null,
  transitionStats = null,
  annualStats = null,
  lossStats = null,
  fireLossStats = null,
  legendClasses = [],
  layerError = null,
  onRetryLayer,
  resetViewTick = 0,
  isCompareMode,
  onToggleCompare,
  compareYearA,
  compareYearB,
  isSidebarOpen = false,
}) => {
  const viewportRef = useRef<HTMLDivElement>(null);
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const compareMapContainerRef = useRef<HTMLDivElement>(null);

  const mapRef = useRef<MapLibreMap | null>(null);
  const compareMapRef = useRef<MapLibreMap | null>(null);
  const syncLockRef = useRef<boolean>(false);
  const hoveredFeatureIdRef = useRef<string | number | null>(null);
  const compareHoveredIdRef = useRef<string | number | null>(null);

  const [basemap, setBasemap] = useState<BasemapMode>('carto_dark');
  const [hoveredMuni, setHoveredMuni] = useState<{ code: string; name: string } | null>(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [compareMapLoaded, setCompareMapLoaded] = useState(false);
  const [rasterOpacity, setRasterOpacity] = useState<number>(0.9);
  const rasterOpacityRef = useRef<number>(0.9);
  const [splitPercent, setSplitPercent] = useState<number>(50);
  const isDraggingSplitRef = useRef<boolean>(false);

  const basemapRef = useRef<BasemapMode>(basemap);
  useEffect(() => {
    basemapRef.current = basemap;
  }, [basemap]);

  const lockedMinZoomRef = useRef<number>(5.8);
  const lockedMaxBoundsRef = useRef<[[number, number], [number, number]]>(EDOMEX_FALLBACK_MAX_BOUNDS);

  useEffect(() => {
    rasterOpacityRef.current = rasterOpacity;
  }, [rasterOpacity]);

  // Strict RN-05 isolation: high-contrast change difference applies only to MapBiomas land_cover
  const effectiveChangeHighlight = isChangeHighlightActive && activeIndicator === 'land_cover';
  const hasPixelTransitionRaster =
    effectiveChangeHighlight &&
    transitionRasterLayer?.status === 'ready' &&
    !!transitionRasterLayer?.tile_url_template;

  // Effective layers for left (single or compare A) and right (compare B):
  // - Single + Diff ON: dimmed basemap + high-contrast pixel-level transition layer
  // - Compare + Diff ON: left = attenuated Year A context, right = dimmed basemap + high-contrast pixel-level transition layer
  const primaryLayer = isCompareMode
    ? compareRasterLayerA
    : hasPixelTransitionRaster
    ? transitionRasterLayer
    : activeRasterLayer;

  const secondaryLayer = isCompareMode
    ? hasPixelTransitionRaster
      ? transitionRasterLayer
      : compareRasterLayerB
    : null;

  const diffVisualRef = useRef<{
    primaryDimmed: boolean;
    primaryAttenuated: boolean;
    secondaryDimmed: boolean;
  }>({
    primaryDimmed: effectiveChangeHighlight,
    primaryAttenuated: isCompareMode && hasPixelTransitionRaster,
    secondaryDimmed: effectiveChangeHighlight,
  });
  useEffect(() => {
    diffVisualRef.current = {
      primaryDimmed: effectiveChangeHighlight,
      primaryAttenuated: isCompareMode && hasPixelTransitionRaster,
      secondaryDimmed: effectiveChangeHighlight,
    };
  }, [effectiveChangeHighlight, isCompareMode, hasPixelTransitionRaster]);

  // Compute dynamic minZoom cleanly via cameraForBounds without hijacking the user's current camera
  const applyDynamicCameraLimits = useCallback((map: MapLibreMap | null) => {
    if (!map) return;
    const cam = map.cameraForBounds(EDOMEX_BBOX as LngLatBoundsLike, { padding: 30 });
    const fittedZoom = cam?.zoom !== undefined ? Math.max(5.8, cam.zoom - 0.12) : 6.2;
    lockedMinZoomRef.current = fittedZoom;
    lockedMaxBoundsRef.current = EDOMEX_FALLBACK_MAX_BOUNDS;
    map.setMinZoom(fittedZoom);
    map.setMaxBounds(EDOMEX_FALLBACK_MAX_BOUNDS);
  }, []);

  // Initialize Primary MapLibre (Left / Single View) strictly bounded to Estado de México
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: BASEMAP_STYLES.carto_dark,
      bounds: EDOMEX_BBOX as LngLatBoundsLike,
      fitBoundsOptions: { padding: 30 },
      maxBounds: EDOMEX_FALLBACK_MAX_BOUNDS,
      minZoom: 5.8,
      maxZoom: 16,
      renderWorldCopies: false,
      dragRotate: false,
      pitchWithRotate: false,
      attributionControl: false,
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    map.addControl(
      new maplibregl.AttributionControl({
        compact: true,
        customAttribution: 'MapBiomas CC BY 4.0 · Hansen GFC v1.13 · INEGI dic-2023 · Esri',
      }),
      'bottom-left'
    );

    map.on('load', () => {
      map.resize();
      applyDynamicCameraLimits(map);
      setMapLoaded(true);
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [applyDynamicCameraLimits]);

  // Initialize & Synchronize Secondary MapLibre for Split-Screen Comparison (HU-VIS-10)
  useEffect(() => {
    if (!isCompareMode) {
      mapRef.current?.resize();
      return;
    }

    const baseMap = mapRef.current;
    if (!compareMapContainerRef.current || !baseMap || compareMapRef.current) return;

    const secondaryMap = new maplibregl.Map({
      container: compareMapContainerRef.current,
      style: BASEMAP_STYLES[basemapRef.current],
      center: baseMap.getCenter(),
      zoom: baseMap.getZoom(),
      bearing: baseMap.getBearing(),
      pitch: baseMap.getPitch(),
      maxBounds: lockedMaxBoundsRef.current,
      minZoom: lockedMinZoomRef.current,
      maxZoom: 16,
      renderWorldCopies: false,
      dragRotate: false,
      pitchWithRotate: false,
      attributionControl: false,
    });

    secondaryMap.on('load', () => {
      setCompareMapLoaded(true);
      secondaryMap.resize();
      requestAnimationFrame(() => secondaryMap.resize());
    });

    const syncFromPrimary = () => {
      if (syncLockRef.current || !compareMapRef.current) return;
      syncLockRef.current = true;
      compareMapRef.current.jumpTo({
        center: baseMap.getCenter(),
        zoom: baseMap.getZoom(),
        bearing: baseMap.getBearing(),
        pitch: baseMap.getPitch(),
      });
      syncLockRef.current = false;
    };

    const syncFromSecondary = () => {
      if (syncLockRef.current || !mapRef.current) return;
      syncLockRef.current = true;
      mapRef.current.jumpTo({
        center: secondaryMap.getCenter(),
        zoom: secondaryMap.getZoom(),
        bearing: secondaryMap.getBearing(),
        pitch: secondaryMap.getPitch(),
      });
      syncLockRef.current = false;
    };

    baseMap.on('move', syncFromPrimary);
    secondaryMap.on('move', syncFromSecondary);

    compareMapRef.current = secondaryMap;

    return () => {
      baseMap.off('move', syncFromPrimary);
      secondaryMap.off('move', syncFromSecondary);
      secondaryMap.remove();
      compareMapRef.current = null;
      setCompareMapLoaded(false);
    };
  }, [isCompareMode, mapLoaded]);

  // Ensure both maps resize cleanly and recalculate dynamic minZoom when viewport dimensions change
  useEffect(() => {
    if (!viewportRef.current) return;
    const observer = new ResizeObserver(() => {
      mapRef.current?.resize();
      compareMapRef.current?.resize();
      applyDynamicCameraLimits(mapRef.current);
      if (compareMapRef.current) {
        compareMapRef.current.setMinZoom(lockedMinZoomRef.current);
        compareMapRef.current.setMaxBounds(lockedMaxBoundsRef.current);
      }
    });
    observer.observe(viewportRef.current);
    return () => observer.disconnect();
  }, [applyDynamicCameraLimits]);

  // Handle basemap style switch across both maps
  const handleBasemapChange = (mode: BasemapMode) => {
    if (mode === basemap) return;
    basemapRef.current = mode;
    setBasemap(mode);
    mapRef.current?.setStyle(BASEMAP_STYLES[mode]);
    compareMapRef.current?.setStyle(BASEMAP_STYLES[mode]);
  };

  // Update raster layer opacity dynamically across both maps
  useEffect(() => {
    if (mapRef.current && mapRef.current.isStyleLoaded() && mapRef.current.getLayer('mapbiomas-raster-layer')) {
      const leftOpacity = diffVisualRef.current.primaryAttenuated ? Math.min(rasterOpacity, 0.48) : rasterOpacity;
      mapRef.current.setPaintProperty('mapbiomas-raster-layer', 'raster-opacity', leftOpacity);
    }
    if (
      compareMapRef.current &&
      compareMapRef.current.isStyleLoaded() &&
      compareMapRef.current.getLayer('mapbiomas-raster-layer')
    ) {
      compareMapRef.current.setPaintProperty('mapbiomas-raster-layer', 'raster-opacity', rasterOpacity);
    }
  }, [rasterOpacity, mapLoaded, compareMapLoaded, isCompareMode, hasPixelTransitionRaster]);

  // Attach vector + raster layers and pointer interactions on Primary Map
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !municipalitiesGeoJSON) return;

    const updatePrimary = () => {
      syncMapSourcesAndLayers(
        map,
        municipalitiesGeoJSON,
        stateGeoJSON,
        selectedMunicipalityCode,
        primaryLayer,
        rasterOpacityRef.current,
        diffVisualRef.current.primaryDimmed,
        diffVisualRef.current.primaryAttenuated,
        basemapRef.current
      );
    };

    if (map.getLayer('mapbiomas-raster-layer')) map.removeLayer('mapbiomas-raster-layer');
    if (map.getSource('mapbiomas-raster')) map.removeSource('mapbiomas-raster');

    updatePrimary();
    map.on('style.load', updatePrimary);
    map.on('styledata', updatePrimary);

    const onMouseMove = (e: MapLayerMouseEvent) => {
      if (!e.features || e.features.length === 0) return;
      map.getCanvas().style.cursor = 'pointer';
      const feat = e.features[0];
      const code = feat.properties?.inegi_code;
      const name = feat.properties?.name;
      if (code && feat.id !== undefined) {
        if (hoveredFeatureIdRef.current !== null) {
          map.setFeatureState({ source: 'municipalities', id: hoveredFeatureIdRef.current }, { hover: false });
        }
        hoveredFeatureIdRef.current = feat.id;
        map.setFeatureState({ source: 'municipalities', id: feat.id }, { hover: true });
        setHoveredMuni({ code: String(code), name: String(name || code) });
      }
    };

    const onMouseLeave = () => {
      map.getCanvas().style.cursor = '';
      if (hoveredFeatureIdRef.current !== null) {
        map.setFeatureState({ source: 'municipalities', id: hoveredFeatureIdRef.current }, { hover: false });
      }
      hoveredFeatureIdRef.current = null;
      setHoveredMuni(null);
    };

    const onClick = (e: MapLayerMouseEvent) => {
      if (!e.features || e.features.length === 0) return;
      const code = e.features[0].properties?.inegi_code;
      if (code) onSelectMunicipality(code);
    };

    map.on('mousemove', 'municipalities-fill', onMouseMove);
    map.on('mouseleave', 'municipalities-fill', onMouseLeave);
    map.on('click', 'municipalities-fill', onClick);

    return () => {
      map.off('style.load', updatePrimary);
      map.off('styledata', updatePrimary);
      map.off('mousemove', 'municipalities-fill', onMouseMove);
      map.off('mouseleave', 'municipalities-fill', onMouseLeave);
      map.off('click', 'municipalities-fill', onClick);
    };
  }, [
    mapLoaded,
    municipalitiesGeoJSON,
    stateGeoJSON,
    selectedMunicipalityCode,
    onSelectMunicipality,
    primaryLayer,
    effectiveChangeHighlight,
    hasPixelTransitionRaster,
    isCompareMode,
  ]);

  // Attach vector + raster layers and pointer interactions on Secondary Map (Year B / High-Contrast Diff)
  useEffect(() => {
    const mapB = compareMapRef.current;
    if (!isCompareMode || !mapB || !compareMapLoaded || !municipalitiesGeoJSON) return;

    const updateSecondary = () => {
      syncMapSourcesAndLayers(
        mapB,
        municipalitiesGeoJSON,
        stateGeoJSON,
        selectedMunicipalityCode,
        secondaryLayer,
        rasterOpacityRef.current,
        diffVisualRef.current.secondaryDimmed,
        false,
        basemapRef.current
      );
    };

    if (mapB.getLayer('mapbiomas-raster-layer')) mapB.removeLayer('mapbiomas-raster-layer');
    if (mapB.getSource('mapbiomas-raster')) mapB.removeSource('mapbiomas-raster');

    updateSecondary();
    mapB.on('style.load', updateSecondary);
    mapB.on('styledata', updateSecondary);

    const onMouseMove = (e: MapLayerMouseEvent) => {
      if (!e.features || e.features.length === 0) return;
      mapB.getCanvas().style.cursor = 'pointer';
      const feat = e.features[0];
      const code = feat.properties?.inegi_code;
      const name = feat.properties?.name;
      if (code && feat.id !== undefined) {
        if (compareHoveredIdRef.current !== null) {
          mapB.setFeatureState({ source: 'municipalities', id: compareHoveredIdRef.current }, { hover: false });
        }
        compareHoveredIdRef.current = feat.id;
        mapB.setFeatureState({ source: 'municipalities', id: feat.id }, { hover: true });
        setHoveredMuni({ code: String(code), name: String(name || code) });
      }
    };

    const onMouseLeave = () => {
      mapB.getCanvas().style.cursor = '';
      if (compareHoveredIdRef.current !== null) {
        mapB.setFeatureState({ source: 'municipalities', id: compareHoveredIdRef.current }, { hover: false });
      }
      compareHoveredIdRef.current = null;
      setHoveredMuni(null);
    };

    const onClick = (e: MapLayerMouseEvent) => {
      if (!e.features || e.features.length === 0) return;
      const code = e.features[0].properties?.inegi_code;
      if (code) onSelectMunicipality(code);
    };

    mapB.on('mousemove', 'municipalities-fill', onMouseMove);
    mapB.on('mouseleave', 'municipalities-fill', onMouseLeave);
    mapB.on('click', 'municipalities-fill', onClick);

    return () => {
      mapB.off('style.load', updateSecondary);
      mapB.off('styledata', updateSecondary);
      mapB.off('mousemove', 'municipalities-fill', onMouseMove);
      mapB.off('mouseleave', 'municipalities-fill', onMouseLeave);
      mapB.off('click', 'municipalities-fill', onClick);
    };
  }, [
    isCompareMode,
    compareMapLoaded,
    municipalitiesGeoJSON,
    stateGeoJSON,
    selectedMunicipalityCode,
    onSelectMunicipality,
    secondaryLayer,
    effectiveChangeHighlight,
  ]);

  // Update selected highlight & dimming veil across active maps without solid red municipal polygons
  useEffect(() => {
    for (const m of [mapRef.current, compareMapRef.current]) {
      if (!m || !m.isStyleLoaded() || !m.getLayer('municipalities-fill') || !m.getLayer('municipalities-borders')) {
        continue;
      }
      const layerForMap = m === compareMapRef.current ? secondaryLayer : primaryLayer;
      const rasterReadyForMap = layerForMap?.status === 'ready' && !!layerForMap?.tile_url_template;
      const { fillColor, fillOpacity } = buildMunicipalFillPaint(
        selectedMunicipalityCode,
        rasterReadyForMap,
        effectiveChangeHighlight,
        basemapRef.current
      );

      m.setPaintProperty('municipalities-fill', 'fill-color', fillColor);
      m.setPaintProperty('municipalities-fill', 'fill-opacity', fillOpacity);

      m.setPaintProperty('municipalities-borders', 'line-color', [
        'case',
        ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
        '#34d399',
        effectiveChangeHighlight ? '#64748b' : '#475569',
      ]);

      m.setPaintProperty('municipalities-borders', 'line-width', [
        'case',
        ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
        3.0,
        1.0,
      ]);
    }
  }, [
    selectedMunicipalityCode,
    compareMapLoaded,
    effectiveChangeHighlight,
    basemap,
    mapLoaded,
    primaryLayer,
    secondaryLayer,
  ]);

  // Camera flyTo on municipality selection or explicit state reset (waits for mapLoaded to avoid load race)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !selectedMunicipality) return;

    if (selectedMunicipality.inegi_code === '15') {
      map.fitBounds(EDOMEX_BBOX as LngLatBoundsLike, { padding: 30, duration: 1200 });
    } else if (selectedMunicipality.bbox) {
      map.fitBounds(selectedMunicipality.bbox as LngLatBoundsLike, {
        padding: 60,
        maxZoom: 13,
        duration: 1200,
      });
    }
  }, [selectedMunicipality, mapLoaded, resetViewTick]);

  const resetView = useCallback(() => {
    if (!mapRef.current) return;
    mapRef.current.fitBounds(EDOMEX_BBOX as LngLatBoundsLike, { padding: 30, duration: 1000 });
  }, []);

  // Split curtain pointer handlers
  const updateSplitFromClientX = useCallback((clientX: number) => {
    if (!viewportRef.current) return;
    const rect = viewportRef.current.getBoundingClientRect();
    if (rect.width <= 0) return;
    const rawPct = ((clientX - rect.left) / rect.width) * 100;
    setSplitPercent(Math.min(95, Math.max(5, rawPct)));
  }, []);

  const handleSliderPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    isDraggingSplitRef.current = true;
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handleSliderPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isDraggingSplitRef.current) return;
    updateSplitFromClientX(e.clientX);
  };

  const handleSliderPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isDraggingSplitRef.current) return;
    isDraggingSplitRef.current = false;
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      // Ignore if pointer capture already released
    }
  };

  const handleSliderKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      setSplitPercent((prev) => Math.max(5, prev - 3));
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      setSplitPercent((prev) => Math.min(95, prev + 3));
    }
  };

  const fromYr = Math.min(compareYearA, compareYearB);
  const toYr = Math.max(compareYearA, compareYearB);

  const isCompareAReady = compareRasterLayerA?.status === 'ready' && !!compareRasterLayerA?.tile_url_template;
  const isCompareBReady = secondaryLayer?.status === 'ready' && !!secondaryLayer?.tile_url_template;
  const isRasterActive = isCompareMode
    ? isCompareAReady && isCompareBReady
    : primaryLayer?.status === 'ready' && !!primaryLayer?.tile_url_template;

  const isLayerUnavailable = isCompareMode
    ? !!layerError ||
      compareRasterLayerA?.status === 'unavailable' ||
      secondaryLayer?.status === 'unavailable'
    : !!layerError || primaryLayer?.status === 'unavailable';

  // Exact municipal variation lookup for hover tooltip when comparing / inspecting differences
  const hoveredMuniChange = hoveredMuni && municipalChanges?.data_status === 'ready'
    ? municipalChanges.items.find((item) => item.region_id === hoveredMuni.code) || null
    : null;

  // Selected territory summary delta between fromYr and toYr
  const selectedSeriesFrom = annualStats?.series?.find((s) => s.year === fromYr);
  const selectedSeriesTo = annualStats?.series?.find((s) => s.year === toYr);
  const selectedForestFromHa = selectedSeriesFrom?.total_forest_approved_ha ?? null;
  const selectedForestToHa = selectedSeriesTo?.total_forest_approved_ha ?? null;
  const selectedForestDeltaHa =
    selectedForestFromHa !== null && selectedForestToHa !== null
      ? selectedForestToHa - selectedForestFromHa
      : null;
  const selectedForestDeltaPct =
    selectedForestFromHa !== null && selectedForestFromHa > 0 && selectedForestDeltaHa !== null
      ? (selectedForestDeltaHa / selectedForestFromHa) * 100
      : null;

  const showDiffSummary =
    activeIndicator === 'land_cover' &&
    fromYr < toYr &&
    (effectiveChangeHighlight || isCompareMode);

  const resolvedLegendItems = hasPixelTransitionRaster
    ? [
        ...(transitionRasterLayer?.legend || []),
        { label: 'Terreno sin cambio (atenuado)', color: '#475569' },
        { label: 'Sin observación (no-data, clase 27)', color: '#94a3b8' },
      ]
    : primaryLayer?.legend && primaryLayer.legend.length > 0
    ? primaryLayer.legend
    : activeIndicator === 'tree_cover_loss' || activeIndicator === 'fire_loss'
    ? [
        { label: 'Pérdida temprana (2010–2014)', color: '#f59e0b' },
        { label: 'Pérdida intermedia (2015–2019)', color: '#ea580c' },
        { label: 'Pérdida reciente (2020–2025)', color: '#dc2626' },
      ]
    : legendClasses.map((c) => ({ code: c.code, label: c.name_es, color: c.hex_color }));

  const legendSourceBadge =
    activeIndicator === 'fire_loss' || primaryLayer?.indicator === 'fire_loss'
      ? 'UMD Incendios v1.13'
      : hasPixelTransitionRaster
      ? `Cambios ${fromYr}→${toYr}`
      : activeIndicator === 'land_cover'
      ? 'MapBiomas Col. 1.0'
      : 'Hansen v1.13';

  return (
    <div
      ref={viewportRef}
      className="relative w-full h-full min-h-0 overflow-hidden select-none"
      style={{ backgroundColor: BASEMAP_MASK_COLORS[basemap] }}
    >
      {/* Base Map Wrapper (isolated from .maplibregl-map position:relative override) */}
      <div className="absolute inset-0 w-full h-full">
        <div ref={mapContainerRef} className="w-full h-full" />
      </div>

      {/* Synchronized Secondary Map Wrapper for Compare Mode (Year B Right Side, strictly overlaid) */}
      {isCompareMode && (
        <div
          className="absolute inset-0 w-full h-full"
          style={{ clipPath: `inset(0 0 0 ${splitPercent}%)` }}
        >
          <div ref={compareMapContainerRef} className="w-full h-full" />
        </div>
      )}

      {/* Draggable Split Curtain Control (HU-VIS-10 / Mockup Pantalla 4) */}
      {isCompareMode && (
        <div
          role="slider"
          tabIndex={0}
          aria-label="Cortinilla de comparación multitemporal"
          aria-valuemin={5}
          aria-valuemax={95}
          aria-valuenow={Math.round(splitPercent)}
          onPointerDown={handleSliderPointerDown}
          onPointerMove={handleSliderPointerMove}
          onPointerUp={handleSliderPointerUp}
          onPointerCancel={handleSliderPointerUp}
          onKeyDown={handleSliderKeyDown}
          className="absolute inset-y-0 z-20 w-8 -ml-4 flex items-center justify-center cursor-ew-resize touch-none focus:outline-none group"
          style={{ left: `${splitPercent}%` }}
          title={`Desliza para contrastar ${compareYearA} (izquierda) vs ${compareYearB} (derecha)`}
        >
          <div className="h-full w-0.5 bg-[#F4F1EA] shadow-[0_0_12px_rgba(27,42,36,0.6)] pointer-events-none" />
          <div className="absolute w-11 h-11 rounded-full bg-[#E0643A] group-hover:bg-[#EB7147] border-2 border-[#F4F1EA] text-white shadow-[0_8px_22px_rgba(27,42,36,0.45)] flex items-center justify-center transition-transform group-hover:scale-105 pointer-events-none">
            <ChevronsLeftRight className="w-5 h-5" />
          </div>
        </div>
      )}

      {/* Consolidated Top-Left Floating Map Command HUD (shifts cleanly when floating drawer opens) */}
      <div
        className={`absolute top-3 z-10 flex flex-col gap-1.5 pointer-events-none transition-[left] duration-300 max-w-[calc(100%-24px)] ${
          isSidebarOpen ? 'left-3 sm:left-[356px]' : 'left-3'
        }`}
      >
        {/* Single Compact Command Bar: Mode + Quick Year Stepper + Compare + Solo Cambios */}
        <div className="pointer-events-auto flex flex-wrap items-center gap-1 sm:gap-1.5 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-2 py-1 rounded-full shadow-lg text-xs text-[#1B2A24]">
          {/* Status Indicator Dot + Mode Label */}
          <div
            className="flex items-center gap-1.5 pl-1 pr-0.5"
            title={
              isRasterActive
                ? 'Capa satelital 30 m activa'
                : isLayerUnavailable
                ? 'Capa satelital no disponible temporalmente'
                : 'Capa en cola de ingesta estatal'
            }
          >
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${
                isRasterActive
                  ? 'bg-[#10B981]'
                  : isLayerUnavailable
                  ? 'bg-[#E0643A]'
                  : 'bg-[#6B8B78]'
              }`}
            />
            <span className="font-semibold text-[#1B2A24] tracking-tight text-[11px] sm:text-xs">
              {hasPixelTransitionRaster
                ? 'Cambios'
                : activeIndicator === 'fire_loss' || primaryLayer?.indicator === 'fire_loss'
                ? 'Zonas incendiadas'
                : activeIndicator === 'land_cover'
                ? 'Cobertura'
                : 'Pérdida Hansen'}
            </span>
          </div>

          <div className="w-px h-4 bg-[#6B8B78]/25" />

          {/* Direct Year Stepper (Single Mode) or Compare / Diff Range Badge */}
          {isCompareMode || hasPixelTransitionRaster ? (
            <span className="inline-flex items-center gap-1 bg-[#355044] text-[#F4F1EA] px-2 py-0.5 rounded-full text-[11px] font-semibold tabular-nums">
              <span>{fromYr}</span>
              <span className="text-[#A3C962]">{isCompareMode ? '↔' : '→'}</span>
              <span>{toYr}</span>
            </span>
          ) : (
            <div className="inline-flex items-center gap-0.5 bg-[#D9D1B8]/80 rounded-full p-0.5">
              {onChangeYear && (
                <button
                  type="button"
                  disabled={selectedYear <= 2010}
                  onClick={() => onChangeYear(Math.max(2010, selectedYear - 1))}
                  aria-label="Año anterior"
                  title="Año anterior"
                  className="p-0.5 rounded-full text-[#355044] hover:bg-[#EAE4D3] disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>
              )}
              <span className="px-2 py-0.5 rounded-full bg-[#E0643A] text-white text-[11px] font-bold tabular-nums">
                {selectedYear}
              </span>
              {onChangeYear && (
                <button
                  type="button"
                  disabled={selectedYear >= 2025}
                  onClick={() => onChangeYear(Math.min(2025, selectedYear + 1))}
                  aria-label="Año siguiente"
                  title="Año siguiente"
                  className="p-0.5 rounded-full text-[#355044] hover:bg-[#EAE4D3] disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          )}

          {/* Quick Compare Mode Toggle */}
          {onToggleCompare && (
            <button
              type="button"
              aria-pressed={isCompareMode}
              onClick={() => onToggleCompare(!isCompareMode)}
              className={`inline-flex items-center gap-1 px-2 sm:px-2.5 py-1 rounded-full text-[11px] font-semibold transition-colors ${
                isCompareMode
                  ? 'bg-[#E0643A] text-white shadow-xs'
                  : 'bg-[#D9D1B8]/80 text-[#1B2A24] hover:bg-[#B9C8B2]'
              }`}
              title="Activar o desactivar cortinilla comparativa"
            >
              <SplitSquareHorizontal className="w-3 h-3" />
              <span className="hidden md:inline">Comparar</span>
            </button>
          )}

          {/* Quick High-Contrast Change Diff Toggle (strictly MapBiomas land_cover per RN-05) */}
          {onToggleChangeHighlight && activeIndicator === 'land_cover' && (
            <button
              type="button"
              aria-pressed={effectiveChangeHighlight}
              onClick={() => onToggleChangeHighlight(!isChangeHighlightActive)}
              className={`inline-flex items-center gap-1 px-2 sm:px-2.5 py-1 rounded-full text-[11px] font-semibold transition-colors ${
                effectiveChangeHighlight
                  ? 'bg-[#355044] text-[#F4F1EA] shadow-xs'
                  : 'bg-[#D9D1B8]/80 text-[#1B2A24] hover:bg-[#B9C8B2]'
              }`}
              title={`Resaltar solo píxeles modificados (${fromYr}→${toYr})`}
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  effectiveChangeHighlight ? 'bg-[#F59E0B]' : 'bg-[#6B8B78]'
                }`}
              />
              <span>Solo cambios</span>
            </button>
          )}
        </div>

        {/* Layer Unavailable Alert (only shown on real error) */}
        {isLayerUnavailable && (
          <div className="pointer-events-auto self-start bg-[#F9DFD5]/95 backdrop-blur border border-[#E0643A]/40 px-3 py-1.5 rounded-full text-xs text-[#1B2A24] shadow-md font-medium flex items-center gap-2">
            <AlertTriangle className="w-3.5 h-3.5 text-[#E0643A] shrink-0" />
            <span>Capa satelital no disponible temporalmente</span>
            {onRetryLayer && (
              <button
                type="button"
                onClick={onRetryLayer}
                className="inline-flex items-center gap-1 bg-[#E0643A] hover:bg-[#c9532b] text-white px-2.5 py-0.5 rounded-full text-[11px] font-semibold transition-colors"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Reintentar</span>
              </button>
            )}
          </div>
        )}

        {/* Slim Single-Row Difference Summary Chip */}
        {showDiffSummary && (selectedForestDeltaHa !== null || transitionStats?.changed_area_ha != null) && (
          <div className="pointer-events-auto self-start bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-3 py-1.5 rounded-full shadow-md text-[11px] text-[#1B2A24] flex flex-wrap items-center gap-2 tabular-nums">
            <span className="font-semibold text-[#355044]">
              {fromYr}→{toYr}
            </span>
            {selectedForestDeltaHa !== null && (
              <span
                className={`font-semibold ${
                  selectedForestDeltaHa < -5
                    ? 'text-[#B45309]'
                    : selectedForestDeltaHa > 5
                    ? 'text-[#047857]'
                    : 'text-[#355044]'
                }`}
              >
                Balance: {selectedForestDeltaHa >= 0 ? '+' : ''}
                {Math.round(selectedForestDeltaHa).toLocaleString('es-MX')} ha
                {selectedForestDeltaPct !== null
                  ? ` (${selectedForestDeltaPct >= 0 ? '+' : ''}${selectedForestDeltaPct.toFixed(1)}%)`
                  : ''}
              </span>
            )}
            {transitionStats?.data_status === 'ready' && transitionStats.changed_area_ha != null && (
              <>
                <span className="text-[#6B8B78]/50">·</span>
                <span className="text-[#6B8B78]">
                  Modificado:{' '}
                  <strong className="text-[#1B2A24]">
                    {Math.round(transitionStats.changed_area_ha).toLocaleString('es-MX')} ha
                  </strong>
                </span>
              </>
            )}
          </div>
        )}

        {/* Compact Hovered Municipality Tooltip Pill */}
        {hoveredMuni && (
          <div className="self-start bg-[#EAE4D3]/95 backdrop-blur border border-[#6B8B78]/30 px-3 py-1.5 rounded-full text-xs text-[#1B2A24] shadow-md font-medium flex flex-wrap items-center gap-2">
            <span className="font-semibold text-[#1B2A24]">
              {hoveredMuni.name} ({hoveredMuni.code})
            </span>
            {showDiffSummary && hoveredMuniChange && hoveredMuniChange.delta_forest_ha != null && (
              <span
                className={`text-[11px] font-semibold tabular-nums ${
                  hoveredMuniChange.delta_forest_ha < -5
                    ? 'text-[#B45309]'
                    : hoveredMuniChange.delta_forest_ha > 5
                    ? 'text-[#047857]'
                    : 'text-[#355044]'
                }`}
              >
                Δ {fromYr}→{toYr}: {hoveredMuniChange.delta_forest_ha >= 0 ? '+' : ''}
                {hoveredMuniChange.delta_forest_ha.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
                {hoveredMuniChange.forest_from_ha != null && hoveredMuniChange.forest_from_ha > 0
                  ? ` (${((hoveredMuniChange.delta_forest_ha / hoveredMuniChange.forest_from_ha) * 100).toFixed(1)}%)`
                  : ''}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Top-Right Compact Floating Controls (drops below command bar on mobile so they never overlap) */}
      <div className="absolute top-14 md:top-3 right-3 z-10 flex flex-col items-end gap-1.5">
        <div className="flex items-center gap-1 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 p-1 rounded-full shadow-lg">
          {/* Opacity slider for active raster layer */}
          {isRasterActive && (
            <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-0.5 bg-[#F4F1EA] rounded-full text-[11px] text-[#1B2A24] border border-[#6B8B78]/20">
              <Eye className="w-3 h-3 text-[#355044] shrink-0" />
              <input
                type="range"
                min="0.2"
                max="1.0"
                step="0.05"
                value={rasterOpacity}
                onChange={(e) => setRasterOpacity(parseFloat(e.target.value))}
                className="w-14 h-1 accent-[#355044] cursor-pointer"
                aria-label="Opacidad de capa satelital"
                title={`Opacidad del mosaico: ${Math.round(rasterOpacity * 100)}%`}
              />
              <span className="text-[11px] font-semibold text-[#355044] w-7 text-right tabular-nums">
                {Math.round(rasterOpacity * 100)}%
              </span>
            </div>
          )}

          <button
            type="button"
            onClick={() => handleBasemapChange('carto_dark')}
            className={`p-1.5 rounded-full transition-all ${basemap === 'carto_dark' ? 'bg-[#355044] text-white shadow-xs' : 'text-[#355044] hover:bg-[#D9D1B8]'}`}
            title="Mapa Oscuro"
            aria-label="Mapa Oscuro"
          >
            <Moon className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handleBasemapChange('carto_positron')}
            className={`p-1.5 rounded-full transition-all ${basemap === 'carto_positron' ? 'bg-[#355044] text-white shadow-xs' : 'text-[#355044] hover:bg-[#D9D1B8]'}`}
            title="Mapa Claro"
            aria-label="Mapa Claro"
          >
            <Sun className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handleBasemapChange('satellite')}
            className={`p-1.5 rounded-full transition-all ${basemap === 'satellite' ? 'bg-[#355044] text-white shadow-xs' : 'text-[#355044] hover:bg-[#D9D1B8]'}`}
            title="Satélite"
            aria-label="Satélite"
          >
            <Globe className="w-3.5 h-3.5" />
          </button>
          <div className="w-px h-4 bg-[#6B8B78]/20 mx-0.5" />
          <button
            type="button"
            onClick={resetView}
            className="p-1.5 rounded-full text-[#355044] hover:bg-[#D9D1B8] transition-all"
            title="Centrar en Estado de México"
            aria-label="Centrar en Estado de México"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>

        {isCompareMode && (
          <div className="bg-[#EAE4D3]/95 backdrop-blur-md border border-[#F59E0B]/40 px-3 py-1 rounded-full shadow-md flex items-center gap-1.5 text-[11px] text-[#1B2A24]">
            <span className={`w-2 h-2 rounded-full ${hasPixelTransitionRaster ? 'bg-[#F59E0B]' : 'bg-[#E0643A]'}`} />
            <span className="font-semibold text-[#1B2A24]">
              {hasPixelTransitionRaster
                ? `Derecha: Solo cambios (${fromYr} → ${toYr})`
                : `Derecha: ${compareYearB}`}
            </span>
          </div>
        )}
      </div>

      {/* Interactive Data-Driven Legend Widget */}
      <InteractiveLegend
        activeIndicator={activeIndicator}
        selectedYear={selectedYear}
        onChangeYear={onChangeYear}
        isCompareMode={isCompareMode}
        compareYearA={compareYearA}
        compareYearB={compareYearB}
        hasPixelTransitionRaster={hasPixelTransitionRaster}
        changeDiffFilter={changeDiffFilter}
        onChangeDiffFilter={onChangeDiffFilter}
        resolvedLegendItems={resolvedLegendItems}
        legendClasses={legendClasses}
        legendSourceBadge={legendSourceBadge}
        annualStats={annualStats}
        lossStats={lossStats}
        fireLossStats={fireLossStats}
        transitionStats={transitionStats}
        selectedTerritoryName={selectedMunicipality?.name || 'Estado de México'}
      />
    </div>
  );
};
