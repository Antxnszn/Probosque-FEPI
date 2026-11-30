import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as maplibregl from 'maplibre-gl';
import type { Map as MapLibreMap, LngLatBoundsLike, MapLayerMouseEvent, GeoJSONSource, StyleSpecification } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { Layers, RotateCcw, Moon, Sun, Globe, Eye, AlertTriangle, RefreshCw, ChevronDown, ChevronUp } from 'lucide-react';
import type { RegionSummary, BasemapMode, LayerSpec, LegendClass } from '../types/forest';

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
  legendClasses?: LegendClass[];
  layerError?: string | null;
  onRetryLayer?: () => void;
  isCompareMode: boolean;
  compareYearA: number;
  compareYearB: number;
}

// Bounding box for entire Estado de México
const EDOMEX_BBOX: [number, number, number, number] = [-100.6131, 18.3669, -98.5969, 20.2859];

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

export const ForestMap: React.FC<ForestMapProps> = ({
  municipalitiesGeoJSON,
  stateGeoJSON,
  selectedMunicipalityCode,
  selectedMunicipality,
  onSelectMunicipality,
  activeIndicator,
  selectedYear,
  activeRasterLayer,
  legendClasses = [],
  layerError = null,
  onRetryLayer,
  isCompareMode,
  compareYearA,
  compareYearB,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const hoveredFeatureIdRef = useRef<string | number | null>(null);

  const [basemap, setBasemap] = useState<BasemapMode>('carto_dark');
  const [hoveredMuniName, setHoveredMuniName] = useState<string | null>(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [rasterOpacity, setRasterOpacity] = useState<number>(0.85);
  const [showAllLegend, setShowAllLegend] = useState<boolean>(false);

  // Initialize MapLibre
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: BASEMAP_STYLES.carto_dark,
      bounds: EDOMEX_BBOX as LngLatBoundsLike,
      fitBoundsOptions: { padding: 30 },
      attributionControl: false,
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    map.addControl(
      new maplibregl.AttributionControl({
        compact: true,
        customAttribution: 'MapBiomas CC BY 4.0 · INEGI dic-2023 · Esri',
      }),
      'bottom-left'
    );

    map.on('load', () => {
      setMapLoaded(true);
      map.resize();
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Ensure map resizes when container dimension changes
  useEffect(() => {
    if (!mapContainerRef.current) return;
    const observer = new ResizeObserver(() => {
      mapRef.current?.resize();
    });
    observer.observe(mapContainerRef.current);
    return () => observer.disconnect();
  }, []);

  // Handle basemap style switch
  const handleBasemapChange = (mode: BasemapMode) => {
    if (!mapRef.current || mode === basemap) return;
    setBasemap(mode);
    mapRef.current.setStyle(BASEMAP_STYLES[mode]);
  };

  // Update raster layer opacity dynamically
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    if (map.getLayer('mapbiomas-raster-layer')) {
      map.setPaintProperty('mapbiomas-raster-layer', 'raster-opacity', rasterOpacity);
    }
  }, [rasterOpacity, mapLoaded]);

  // Add vector sources and layers when map is ready and GeoJSON is available
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !municipalitiesGeoJSON) return;

    const isRasterReady = activeRasterLayer?.status === 'ready' && !!activeRasterLayer?.tile_url_template;

    const updateLayers = () => {
      if (!map.isStyleLoaded()) return;

      // 0. Manage MapBiomas classified raster layer
      const RASTER_SRC = 'mapbiomas-raster';
      const RASTER_LYR = 'mapbiomas-raster-layer';

      if (isRasterReady && activeRasterLayer?.tile_url_template) {
        if (!map.getSource(RASTER_SRC)) {
          map.addSource(RASTER_SRC, {
            type: 'raster',
            tiles: [activeRasterLayer.tile_url_template],
            tileSize: 256,
            attribution: 'MapBiomas México Colección 1.0 (CC BY 4.0)',
          });
        }
      }

      // 1. Add Municipalities Source
      if (!map.getSource('municipalities')) {
        map.addSource('municipalities', {
          type: 'geojson',
          data: municipalitiesGeoJSON,
          generateId: true,
        });
      } else {
        (map.getSource('municipalities') as GeoJSONSource).setData(municipalitiesGeoJSON);
      }

      // 2. Add State Source
      if (stateGeoJSON) {
        if (!map.getSource('state-boundary')) {
          map.addSource('state-boundary', {
            type: 'geojson',
            data: stateGeoJSON,
          });
        } else {
          (map.getSource('state-boundary') as GeoJSONSource).setData(stateGeoJSON);
        }
      }

      // 3. Add Raster Layer (underneath borders & fills)
      if (isRasterReady && map.getSource(RASTER_SRC) && !map.getLayer(RASTER_LYR)) {
        map.addLayer({
          id: RASTER_LYR,
          type: 'raster',
          source: RASTER_SRC,
          paint: {
            'raster-opacity': rasterOpacity,
            'raster-fade-duration': 300,
          },
        });
      }

      // 4. Municipal Fill Layer (interactive hover & selection)
      if (!map.getLayer('municipalities-fill')) {
        map.addLayer({
          id: 'municipalities-fill',
          type: 'fill',
          source: 'municipalities',
          paint: {
            'fill-color': [
              'case',
              ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
              '#10b981', // emerald-500 when selected
              ['boolean', ['feature-state', 'hover'], false],
              '#059669', // emerald-600 on hover
              '#1e293b', // slate-800 default
            ],
            'fill-opacity': isRasterReady
              ? [
                  'case',
                  ['boolean', ['feature-state', 'hover'], false],
                  0.25,
                  0.0, // transparent so the classified raster shines through
                ]
              : [
                  'case',
                  ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
                  0.45,
                  ['boolean', ['feature-state', 'hover'], false],
                  0.35,
                  0.12,
                ],
          },
        });
      } else {
        // Update fill-opacity based on whether raster is active
        map.setPaintProperty(
          'municipalities-fill',
          'fill-opacity',
          isRasterReady
            ? [
                'case',
                ['boolean', ['feature-state', 'hover'], false],
                0.25,
                0.0,
              ]
            : [
                'case',
                ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
                0.45,
                ['boolean', ['feature-state', 'hover'], false],
                0.35,
                0.12,
              ]
        );
      }

      // 5. Municipal Borders Line Layer
      if (!map.getLayer('municipalities-borders')) {
        map.addLayer({
          id: 'municipalities-borders',
          type: 'line',
          source: 'municipalities',
          paint: {
            'line-color': [
              'case',
              ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
              '#34d399', // bright emerald
              '#475569', // slate-600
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

      // 6. State Perimeter Outline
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

      // Ensure proper layer ordering (raster at bottom, borders on top)
      if (map.getLayer(RASTER_LYR) && map.getLayer('municipalities-borders')) {
        map.moveLayer(RASTER_LYR, 'municipalities-fill');
      }
    };

    // If raster template changed, remove existing raster layer & source to force reload
    if (map.getLayer('mapbiomas-raster-layer')) {
      map.removeLayer('mapbiomas-raster-layer');
    }
    if (map.getSource('mapbiomas-raster')) {
      map.removeSource('mapbiomas-raster');
    }

    updateLayers();
    map.on('styledata', updateLayers);

    // Mouse interactions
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
        setHoveredMuniName(`${name} (${code})`);
      }
    };

    const onMouseLeave = () => {
      map.getCanvas().style.cursor = '';
      if (hoveredFeatureIdRef.current !== null) {
        map.setFeatureState({ source: 'municipalities', id: hoveredFeatureIdRef.current }, { hover: false });
      }
      hoveredFeatureIdRef.current = null;
      setHoveredMuniName(null);
    };

    const onClick = (e: MapLayerMouseEvent) => {
      if (!e.features || e.features.length === 0) return;
      const code = e.features[0].properties?.inegi_code;
      if (code) {
        onSelectMunicipality(code);
      }
    };

    map.on('mousemove', 'municipalities-fill', onMouseMove);
    map.on('mouseleave', 'municipalities-fill', onMouseLeave);
    map.on('click', 'municipalities-fill', onClick);

    return () => {
      map.off('styledata', updateLayers);
      map.off('mousemove', 'municipalities-fill', onMouseMove);
      map.off('mouseleave', 'municipalities-fill', onMouseLeave);
      map.off('click', 'municipalities-fill', onClick);
    };
  }, [mapLoaded, municipalitiesGeoJSON, stateGeoJSON, selectedMunicipalityCode, onSelectMunicipality, activeRasterLayer]);

  // Update selected highlight when selectedMunicipalityCode changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.getLayer('municipalities-fill') || !map.getLayer('municipalities-borders')) return;

    map.setPaintProperty('municipalities-fill', 'fill-color', [
      'case',
      ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
      '#10b981',
      ['boolean', ['feature-state', 'hover'], false],
      '#059669',
      '#1e293b',
    ]);

    map.setPaintProperty('municipalities-borders', 'line-color', [
      'case',
      ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
      '#34d399',
      '#475569',
    ]);

    map.setPaintProperty('municipalities-borders', 'line-width', [
      'case',
      ['==', ['get', 'inegi_code'], selectedMunicipalityCode || ''],
      3.0,
      1.2,
    ]);
  }, [selectedMunicipalityCode]);

  // Camera flyTo on municipality selection
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedMunicipality) return;

    if (selectedMunicipality.inegi_code === '15') {
      // Entire state
      map.fitBounds(EDOMEX_BBOX as LngLatBoundsLike, { padding: 40, duration: 1200 });
    } else if (selectedMunicipality.bbox) {
      map.fitBounds(selectedMunicipality.bbox as LngLatBoundsLike, {
        padding: 60,
        maxZoom: 13,
        duration: 1200,
      });
    }
  }, [selectedMunicipality]);

  const resetView = useCallback(() => {
    if (!mapRef.current) return;
    mapRef.current.fitBounds(EDOMEX_BBOX as LngLatBoundsLike, { padding: 30, duration: 1000 });
  }, []);

  const isRasterActive = activeRasterLayer?.status === 'ready' && !!activeRasterLayer?.tile_url_template;
  const isLayerUnavailable = !!layerError || activeRasterLayer?.status === 'unavailable';

  const resolvedLegendItems =
    activeRasterLayer?.legend && activeRasterLayer.legend.length > 0
      ? activeRasterLayer.legend
      : activeIndicator === 'tree_cover_loss'
      ? [{ label: 'Año de pérdida bruta de dosel (2010–2025)', color: '#dc2626' }]
      : legendClasses.map((c) => ({ code: c.code, label: c.name_es, color: c.hex_color }));

  const visibleLegendItems = showAllLegend ? resolvedLegendItems : resolvedLegendItems.slice(0, 8);

  return (
    <div className="relative w-full h-full min-h-0 bg-[#16251E] overflow-hidden flex flex-col select-none">
      {/* Map Container */}
      <div ref={mapContainerRef} className="absolute inset-0 w-full h-full" />

      {/* Floating Header Badge / Indicator Overlay */}
      <div className="absolute top-4 left-4 z-10 flex flex-col gap-2 pointer-events-none">
        <div className="bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 px-3.5 py-2 rounded-full shadow-lg flex items-center gap-2.5 text-xs text-[#1B2A24] pointer-events-auto">
          <div className="w-2.5 h-2.5 rounded-full bg-[#355044] animate-pulse" />
          <span className="font-semibold text-[#1B2A24] tracking-wide">
            {activeIndicator === 'land_cover' ? 'Cobertura y Uso del Suelo' : 'Pérdida Arbórea Bruta'}
          </span>
          <span className="text-[#6B8B78]/40">|</span>
          <span className="bg-[#D9D1B8] text-[#355044] px-2.5 py-0.5 rounded-full font-bold tabular-nums">
            {isCompareMode ? `${compareYearA} vs ${compareYearB}` : selectedYear}
          </span>
        </div>

        {/* Raster Layer Status Pill */}
        <div className="pointer-events-auto">
          {isRasterActive ? (
            <div className="bg-[#E5ECE3] backdrop-blur border border-[#B9C8B2] px-3.5 py-1.5 rounded-full text-xs text-[#355044] shadow-md font-medium flex items-center gap-2 animate-fadeIn">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#6B8B78] opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-[#355044]"></span>
              </span>
              <span>
                {activeIndicator === 'land_cover'
                  ? `MapBiomas México Col. 1.0 (30 m) · Corte ${selectedYear}`
                  : `Hansen GFC v1.13 (30 m) · Corte ${selectedYear}`}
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

        {/* Hovered municipality tooltip banner */}
        {hoveredMuniName && (
          <div className="bg-[#EAE4D3]/95 backdrop-blur border border-[#6B8B78]/30 px-3.5 py-1.5 rounded-full text-xs text-[#1B2A24] shadow-lg font-medium flex items-center gap-2 animate-fadeIn">
            <span className="text-[#6B8B78]">Municipio:</span>
            <span className="font-semibold text-[#1B2A24]">{hoveredMuniName}</span>
          </div>
        )}
      </div>

      {/* Top-Right Floating Controls (Basemap Switcher & Opacity & Reset) */}
      <div className="absolute top-4 right-4 z-10 flex items-center gap-1.5 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 p-1.5 rounded-full shadow-[6px_10px_20px_rgba(27,42,36,0.1)]">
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

      {/* In-Map Dynamic Official Legend (HU-VIS-08) */}
      {resolvedLegendItems.length > 0 && (
        <div className="absolute bottom-6 right-4 z-10 hidden sm:block w-80 bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 p-3.5 rounded-2xl shadow-xl text-xs text-[#1B2A24]">
          <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#6B8B78]/20">
            <span className="font-semibold text-[#1B2A24] flex items-center gap-1.5 font-['Outfit',sans-serif]">
              <Layers className="w-3.5 h-3.5 text-[#355044]" />
              <span>Leyenda oficial ({resolvedLegendItems.length})</span>
            </span>
            <span className="text-[11px] text-[#355044] bg-[#D9D1B8] px-2 py-0.5 rounded-full font-semibold">
              {activeIndicator === 'land_cover' ? 'MapBiomas Col. 1.0' : 'Hansen v1.13'}
            </span>
          </div>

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
