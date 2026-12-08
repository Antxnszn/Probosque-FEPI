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
  Layers,
  RotateCcw,
  Moon,
  Sun,
  Globe,
  Eye,
  AlertTriangle,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  ChevronsLeftRight,
} from 'lucide-react';
import type {
  RegionSummary,
  BasemapMode,
  LayerSpec,
  LegendClass,
  MunicipalChangeMapResponse,
  TransitionStatsResponse,
  AnnualStatsResponse,
} from '../types/forest';

// Explicitly register worker for Vite bundler
maplibregl.setWorkerUrl(maplibreWorkerUrl);

interface ForestMapProps {
  municipalitiesGeoJSON: GeoJSON.FeatureCollection | null;
  stateGeoJSON: GeoJSON.FeatureCollection | null;
  selectedMunicipalityCode: string | null;
  selectedMunicipality: RegionSummary | null;
  onSelectMunicipality: (code: string) => void;
  activeIndicator: 'land_cover' | 'tree_cover_loss';
  selectedYear: number;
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
  legendClasses?: LegendClass[];
  layerError?: string | null;
  onRetryLayer?: () => void;
  resetViewTick?: number;
  isCompareMode: boolean;
  compareYearA: number;
  compareYearB: number;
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
        'raster-resampling': isPixelDiffLayer ? 'nearest' : 'linear',
      },
    });
  } else if (map.getLayer(RASTER_LYR)) {
    map.setPaintProperty(RASTER_LYR, 'raster-opacity', effectiveRasterOpacity);
    map.setPaintProperty(RASTER_LYR, 'raster-saturation', isAttenuatedContextRaster ? -0.7 : 0);
    map.setPaintProperty(RASTER_LYR, 'raster-contrast', isPixelDiffLayer ? 0.12 : 0);
    map.setPaintProperty(RASTER_LYR, 'raster-resampling', isPixelDiffLayer ? 'nearest' : 'linear');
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
  legendClasses = [],
  layerError = null,
  onRetryLayer,
  resetViewTick = 0,
  isCompareMode,
  compareYearA,
  compareYearB,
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
  const [showAllLegend, setShowAllLegend] = useState<boolean>(false);
  const [isMobileLegendOpen, setIsMobileLegendOpen] = useState<boolean>(false);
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
    : activeIndicator === 'tree_cover_loss'
    ? [
        { label: 'Pérdida temprana (2010–2014)', color: '#f59e0b' },
        { label: 'Pérdida intermedia (2015–2019)', color: '#ea580c' },
        { label: 'Pérdida reciente (2020–2025)', color: '#dc2626' },
      ]
    : legendClasses.map((c) => ({ code: c.code, label: c.name_es, color: c.hex_color }));

  const legendSourceBadge = hasPixelTransitionRaster
    ? `Cambios ${fromYr}→${toYr}`
    : activeIndicator === 'land_cover'
    ? 'MapBiomas Col. 1.0'
    : 'Hansen v1.13';

  const visibleLegendItems = showAllLegend ? resolvedLegendItems : resolvedLegendItems.slice(0, 8);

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

      {/* Floating Header Badge / Year A Pill */}
      <div className="absolute top-4 left-4 z-10 flex flex-col gap-2 pointer-events-none">
        {isCompareMode ? (
          <div className="bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-3.5 py-2 rounded-full shadow-lg flex items-center gap-2 text-xs text-[#1B2A24] pointer-events-auto">
            <span className="w-2.5 h-2.5 rounded-full bg-[#355044]" />
            <span className="font-semibold text-[#1B2A24]">
              {compareYearA} {compareYearA === 2010 ? '(Línea base)' : '(Año A · Izquierda)'}
            </span>
          </div>
        ) : (
          <div className="bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 px-3.5 py-2 rounded-full shadow-lg flex items-center gap-2.5 text-xs text-[#1B2A24] pointer-events-auto">
            <div className="w-2.5 h-2.5 rounded-full bg-[#355044] animate-pulse" />
            <span className="font-semibold text-[#1B2A24] tracking-wide">
              {activeIndicator === 'land_cover' ? 'Cobertura y Uso del Suelo' : 'Pérdida Arbórea Bruta'}
            </span>
            <span className="text-[#6B8B78]/40">|</span>
            <span className="bg-[#E0643A] text-white px-2.5 py-0.5 rounded-full font-bold tabular-nums">
              {selectedYear}
            </span>
          </div>
        )}

        {/* Raster Layer Status Pill */}
        <div className="pointer-events-auto">
          {isRasterActive ? (
            <div className="bg-[#E5ECE3] backdrop-blur border border-[#B9C8B2] px-3.5 py-1.5 rounded-full text-xs text-[#355044] shadow-md font-medium flex items-center gap-2 animate-fadeIn">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#6B8B78] opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-[#355044]"></span>
              </span>
              <span>
                {isCompareMode && hasPixelTransitionRaster
                  ? `Antes (${compareYearA}) vs. Solo cambios hacia ${compareYearB} (30 m)`
                  : isCompareMode
                  ? `Comparación sincronizada ${compareYearA} vs ${compareYearB} (30 m)`
                  : hasPixelTransitionRaster
                  ? `Diferencia píxel a píxel ${fromYr}→${toYr} · Terreno sin cambio atenuado (30 m)`
                  : activeIndicator === 'land_cover'
                  ? `MapBiomas México Col. 1.0 (30 m) · Corte ${selectedYear}`
                  : `Hansen GFC v1.13 (30 m, copa ≥ 30%) · Hasta ${selectedYear}`}
              </span>
            </div>
          ) : isLayerUnavailable ? (
            <div className="bg-[#F9DFD5]/95 backdrop-blur border border-[#E0643A]/40 px-3.5 py-1.5 rounded-full text-xs text-[#1B2A24] shadow-md font-medium flex items-center gap-2.5">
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
          ) : (
            <div className="bg-[#EAE4D3]/95 backdrop-blur border border-[#6B8B78]/20 px-3.5 py-1.5 rounded-full text-xs text-[#6B8B78] shadow-md font-medium flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#6B8B78]" />
              <span>Ráster: En cola de ingesta estatal</span>
            </div>
          )}
        </div>

        {/* High-Contrast Difference Summary Strip (Territory Delta + 1-Click Toggle) */}
        {showDiffSummary && (
          <div className="pointer-events-auto max-w-sm bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-3.5 py-2.5 rounded-2xl shadow-lg text-xs text-[#1B2A24] space-y-1.5 animate-fadeIn">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-[#1B2A24] truncate">
                Diferencia {fromYr} → {toYr} · {selectedMunicipality?.name || 'Estado de México'}
              </span>
              {onToggleChangeHighlight && (
                <button
                  type="button"
                  onClick={() => onToggleChangeHighlight(!isChangeHighlightActive)}
                  className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold transition-colors shrink-0 ${
                    effectiveChangeHighlight
                      ? 'bg-[#355044] text-white'
                      : 'bg-[#D9D1B8] text-[#1B2A24] hover:bg-[#B9C8B2]'
                  }`}
                >
                  {effectiveChangeHighlight ? 'Solo cambios: Activo' : 'Resaltar solo cambios'}
                </button>
              )}
            </div>

            {selectedForestDeltaHa !== null && (
              <div className="flex items-baseline justify-between gap-3 text-[11px]">
                <span className="text-[#6B8B78]">Balance forestal neto:</span>
                <span
                  className={`font-semibold tabular-nums ${
                    selectedForestDeltaHa < -5
                      ? 'text-[#B45309]'
                      : selectedForestDeltaHa > 5
                      ? 'text-[#047857]'
                      : 'text-[#355044]'
                  }`}
                >
                  {selectedForestDeltaHa >= 0 ? '+' : ''}
                  {Math.round(selectedForestDeltaHa).toLocaleString('es-MX')} ha
                  {selectedForestDeltaPct !== null
                    ? ` (${selectedForestDeltaPct >= 0 ? '+' : ''}${selectedForestDeltaPct.toFixed(1)}%)`
                    : ''}
                </span>
              </div>
            )}

            {transitionStats?.data_status === 'ready' && transitionStats.changed_area_ha != null && (
              <div className="flex items-center justify-between gap-3 text-[11px] pt-1 border-t border-[#6B8B78]/15 tabular-nums">
                <span className="text-[#6B8B78]">
                  Modificado:{' '}
                  <strong className="text-[#1B2A24]">
                    {Math.round(transitionStats.changed_area_ha).toLocaleString('es-MX')} ha
                  </strong>
                </span>
                {transitionStats.unchanged_area_ha != null && (
                  <span className="text-[#6B8B78]">
                    Sin cambio:{' '}
                    <strong className="text-[#355044]">
                      {Math.round(transitionStats.unchanged_area_ha).toLocaleString('es-MX')} ha
                    </strong>
                  </span>
                )}
              </div>
            )}
          </div>
        )}

        {/* Hovered municipality tooltip banner (enriched with exact Year A -> Year B variation) */}
        {hoveredMuni && (
          <div className="bg-[#EAE4D3]/95 backdrop-blur border border-[#6B8B78]/30 px-3.5 py-2 rounded-2xl text-xs text-[#1B2A24] shadow-lg font-medium space-y-0.5 animate-fadeIn">
            <div className="flex items-center gap-2">
              <span className="text-[#6B8B78]">Municipio:</span>
              <span className="font-semibold text-[#1B2A24]">
                {hoveredMuni.name} ({hoveredMuni.code})
              </span>
            </div>
            {showDiffSummary && hoveredMuniChange && hoveredMuniChange.delta_forest_ha != null && (
              <div className="flex items-center gap-2 text-[11px] tabular-nums">
                <span className="text-[#6B8B78]">Variación {fromYr}→{toYr}:</span>
                <span
                  className={`font-semibold ${
                    hoveredMuniChange.delta_forest_ha < -5
                      ? 'text-[#B45309]'
                      : hoveredMuniChange.delta_forest_ha > 5
                      ? 'text-[#047857]'
                      : 'text-[#355044]'
                  }`}
                >
                  {hoveredMuniChange.delta_forest_ha >= 0 ? '+' : ''}
                  {hoveredMuniChange.delta_forest_ha.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
                  {hoveredMuniChange.forest_from_ha != null && hoveredMuniChange.forest_from_ha > 0
                    ? ` (${((hoveredMuniChange.delta_forest_ha / hoveredMuniChange.forest_from_ha) * 100).toFixed(1)}%)`
                    : ''}
                </span>
                {hoveredMuniChange.forest_from_ha != null && hoveredMuniChange.forest_to_ha != null && (
                  <span className="text-[#6B8B78]">
                    ({Math.round(hoveredMuniChange.forest_from_ha).toLocaleString('es-MX')} →{' '}
                    {Math.round(hoveredMuniChange.forest_to_ha).toLocaleString('es-MX')} ha)
                  </span>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Top-Right Floating Controls (Basemap Switcher, Opacity, Reset & Year B Badge) */}
      <div className="absolute top-4 right-4 z-10 flex flex-col items-end gap-2">
        <div className="flex items-center gap-1.5 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 p-1.5 rounded-full shadow-[6px_10px_20px_rgba(27,42,36,0.1)]">
          {/* Opacity slider for active raster layer */}
          {isRasterActive && (
            <div className="flex items-center gap-2 px-3 py-1 bg-[#F4F1EA] rounded-full text-xs text-[#1B2A24] border border-[#6B8B78]/20 shadow-inner">
              <Eye className="w-3.5 h-3.5 text-[#355044] shrink-0" />
              <input
                type="range"
                min="0.2"
                max="1.0"
                step="0.05"
                value={rasterOpacity}
                onChange={(e) => setRasterOpacity(parseFloat(e.target.value))}
                className="w-16 h-1.5 accent-[#355044] cursor-pointer"
                title={`Opacidad del mosaico: ${Math.round(rasterOpacity * 100)}%`}
              />
              <span className="text-xs font-semibold text-[#355044] w-8 text-right tabular-nums">
                {Math.round(rasterOpacity * 100)}%
              </span>
              <div className="w-px h-4 bg-[#6B8B78]/20 mx-0.5" />
            </div>
          )}

          <button
            onClick={() => handleBasemapChange('carto_dark')}
            className={`p-2 rounded-full transition-all ${basemap === 'carto_dark' ? 'bg-[#355044] text-white shadow-sm' : 'text-[#355044] hover:bg-[#D9D1B8]'}`}
            title="Mapa Oscuro"
          >
            <Moon className="w-4 h-4" />
          </button>
          <button
            onClick={() => handleBasemapChange('carto_positron')}
            className={`p-2 rounded-full transition-all ${basemap === 'carto_positron' ? 'bg-[#355044] text-white shadow-sm' : 'text-[#355044] hover:bg-[#D9D1B8]'}`}
            title="Mapa Claro"
          >
            <Sun className="w-4 h-4" />
          </button>
          <button
            onClick={() => handleBasemapChange('satellite')}
            className={`p-2 rounded-full transition-all ${basemap === 'satellite' ? 'bg-[#355044] text-white shadow-sm' : 'text-[#355044] hover:bg-[#D9D1B8]'}`}
            title="Satélite"
          >
            <Globe className="w-4 h-4" />
          </button>
          <div className="w-px h-5 bg-[#6B8B78]/20 mx-0.5" />
          <button
            onClick={resetView}
            className="p-2 rounded-full text-[#355044] hover:bg-[#D9D1B8] transition-all"
            title="Centrar en Estado de México"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>

        {isCompareMode && (
          <div className="bg-[#EAE4D3]/95 backdrop-blur-md border border-[#F59E0B]/40 px-3.5 py-2 rounded-full shadow-lg flex items-center gap-2 text-xs text-[#1B2A24]">
            <span className={`w-2.5 h-2.5 rounded-full ${hasPixelTransitionRaster ? 'bg-[#F59E0B]' : 'bg-[#E0643A]'}`} />
            <span className="font-semibold text-[#1B2A24]">
              {hasPixelTransitionRaster
                ? `Solo cambios (${fromYr} → ${toYr})`
                : `${compareYearB} ${compareYearB === 2025 ? '(Corte reciente)' : '(Año B · Derecha)'}`}
            </span>
          </div>
        )}
      </div>

      {/* Mobile Legend Toggle Button (HU-VIS-08 & HU-VIS-21) */}
      {resolvedLegendItems.length > 0 && (
        <button
          type="button"
          onClick={() => setIsMobileLegendOpen((prev) => !prev)}
          className="sm:hidden absolute bottom-6 right-14 z-10 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/30 px-3 py-2 rounded-full shadow-lg text-xs font-semibold text-[#1B2A24] flex items-center gap-1.5"
          aria-expanded={isMobileLegendOpen}
          aria-label="Mostrar u ocultar leyenda oficial"
        >
          <Layers className="w-3.5 h-3.5 text-[#355044]" />
          <span>{isMobileLegendOpen ? 'Ocultar leyenda' : 'Leyenda'}</span>
        </button>
      )}

      {/* In-Map Dynamic Official Legend (HU-VIS-08 — offset right-14 so NavigationControl is never obscured) */}
      {resolvedLegendItems.length > 0 && (
        <div
          className={`absolute bottom-16 sm:bottom-6 right-4 sm:right-14 z-10 ${
            isMobileLegendOpen ? 'block' : 'hidden sm:block'
          } w-72 sm:w-80 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 p-3.5 rounded-2xl shadow-xl text-xs text-[#1B2A24]`}
        >
          <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#6B8B78]/20 gap-2">
            <span className="font-semibold text-[#1B2A24] flex items-center gap-1.5 font-['Outfit',sans-serif]">
              <Layers className="w-3.5 h-3.5 text-[#355044]" />
              <span>Leyenda oficial ({resolvedLegendItems.length})</span>
            </span>
            <span className="text-[11px] text-[#355044] bg-[#D9D1B8] px-2 py-0.5 rounded-full font-semibold truncate">
              {legendSourceBadge}
            </span>
          </div>

          {hasPixelTransitionRaster && onChangeDiffFilter && (
            <div className="grid grid-cols-3 gap-1 mb-2.5 bg-[#D9D1B8]/70 p-1 rounded-xl text-[10px] font-semibold">
              {(
                [
                  { id: 'all', label: 'Todos' },
                  { id: 'loss', label: 'Solo pérdida' },
                  { id: 'gain', label: 'Recuperación' },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => onChangeDiffFilter(opt.id)}
                  className={`py-1 px-1.5 rounded-lg transition-colors ${
                    changeDiffFilter === opt.id
                      ? 'bg-[#355044] text-white shadow-xs'
                      : 'text-[#1B2A24] hover:bg-[#D9D1B8]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          )}

          <div className="grid grid-cols-2 gap-x-2.5 gap-y-1.5 text-[11px] max-h-52 overflow-y-auto pr-1">
            {visibleLegendItems.map((item, idx) => (
              <div key={item.code ?? `${item.label}-${idx}`} className="flex items-center gap-1.5 min-w-0" title={item.label}>
                <span
                  className="w-3 h-3 rounded-full shrink-0 border border-[#1B2A24]/15"
                  style={{ backgroundColor: item.color }}
                />
                <span className="truncate">{item.label}</span>
              </div>
            ))}
          </div>

          {activeIndicator === 'tree_cover_loss' && (
            <p className="mt-2 pt-2 border-t border-[#6B8B78]/15 text-[10px] leading-snug text-[#6B8B78]">
              Umbral de dosel ≥ 30%. Mide pérdida bruta de cobertura arbórea y no equivale automáticamente a deforestación permanente ni cambio de uso del suelo (RN-05 / RN-06).
            </p>
          )}

          {resolvedLegendItems.length > 8 && (
            <button
              type="button"
              onClick={() => setShowAllLegend((prev) => !prev)}
              className="mt-2.5 pt-2 border-t border-[#6B8B78]/15 w-full flex items-center justify-center gap-1 text-[11px] font-semibold text-[#355044] hover:text-[#E0643A] transition-colors"
            >
              <span>
                {showAllLegend
                  ? 'Mostrar resumen principal'
                  : `Ver las ${resolvedLegendItems.length} categorías oficiales`}
              </span>
              {showAllLegend ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronUp className="w-3.5 h-3.5" />}
            </button>
          )}
        </div>
      )}
    </div>
  );
};
