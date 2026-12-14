import React, { useState, useMemo, useEffect } from 'react';
import {
  Search,
  MapPin,
  Layers,
  Calendar,
  SplitSquareHorizontal,
  Info,
  Check,
  ChevronRight,
  TreePine,
  Maximize2,
  X,
} from 'lucide-react';
import type { RegionSummary, ForestMetadata, AnnualStatsResponse } from '../types/forest';

interface ViewerSidebarProps {
  municipalities: RegionSummary[];
  selectedCode: string | null;
  onSelectMunicipality: (code: string) => void;
  activeIndicator: 'land_cover' | 'tree_cover_loss' | 'fire_loss';
  onChangeIndicator: (ind: 'land_cover' | 'tree_cover_loss' | 'fire_loss') => void;
  isHansenReady?: boolean;
  isHansenUnavailable?: boolean;
  isFireLossReady?: boolean;
  selectedYear: number;
  onChangeYear: (year: number) => void;
  isCompareMode: boolean;
  onToggleCompare: (active: boolean) => void;
  compareYearA: number;
  onChangeCompareYearA: (year: number) => void;
  compareYearB: number;
  onChangeCompareYearB: (year: number) => void;
  isChangeHighlightActive?: boolean;
  onToggleChangeHighlight?: (active: boolean) => void;
  annualStats?: AnnualStatsResponse | null;
  metadata: ForestMetadata | null;
  onOpenMetadataModal: () => void;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
}

function normalizeSearchText(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

export const ViewerSidebar: React.FC<ViewerSidebarProps> = ({
  municipalities,
  selectedCode,
  onSelectMunicipality,
  activeIndicator,
  onChangeIndicator,
  isHansenReady = false,
  isHansenUnavailable = false,
  isFireLossReady = false,
  selectedYear,
  onChangeYear,
  isCompareMode,
  onToggleCompare,
  compareYearA,
  onChangeCompareYearA,
  compareYearB,
  onChangeCompareYearB,
  isChangeHighlightActive = false,
  onToggleChangeHighlight,
  annualStats = null,
  metadata,
  onOpenMetadataModal,
  isOpenMobile,
  onCloseMobile,
}) => {
  const [searchQuery, setSearchQuery] = useState('');

  // Accent-insensitive filter for municipalities (HU-VIS-04)
  const filteredMunicipalities = useMemo(() => {
    const q = normalizeSearchText(searchQuery);
    if (!q) return municipalities;
    return municipalities.filter(
      (m) =>
        normalizeSearchText(m.name).includes(q) ||
        m.inegi_code.includes(q) ||
        m.cve_mun.includes(q)
    );
  }, [municipalities, searchQuery]);

  const years = metadata?.years_available || Array.from({ length: 16 }, (_, i) => 2010 + i);

  // Compute class deltas between compareYearA and compareYearB strictly for MapBiomas land_cover (RN-05 / HU-VIS-10)
  const detectedContrasts = useMemo(() => {
    if (!isCompareMode || activeIndicator !== 'land_cover' || annualStats?.data_status !== 'ready') return [];
    const seriesA = annualStats.series.find((s) => s.year === compareYearA);
    const seriesB = annualStats.series.find((s) => s.year === compareYearB);
    if (!seriesA || !seriesB) return [];

    const merged = new Map<
      number,
      { code: number; name_es: string; hex_color: string; valA: number; valB: number }
    >();
    for (const c of seriesA.classes) {
      if (c.code === 27) continue;
      merged.set(c.code, {
        code: c.code,
        name_es: c.name_es,
        hex_color: c.hex_color,
        valA: c.area_ha ?? 0,
        valB: 0,
      });
    }
    for (const c of seriesB.classes) {
      if (c.code === 27) continue;
      const existing = merged.get(c.code);
      if (existing) {
        existing.valB = c.area_ha ?? 0;
      } else {
        merged.set(c.code, {
          code: c.code,
          name_es: c.name_es,
          hex_color: c.hex_color,
          valA: 0,
          valB: c.area_ha ?? 0,
        });
      }
    }

    const deltas = Array.from(merged.values())
      .map((item) => ({
        code: item.code,
        name_es: item.name_es,
        hex_color: item.hex_color,
        deltaHa: item.valB - item.valA,
      }))
      .filter((d) => Math.abs(d.deltaHa) >= 0.5)
      .sort((a, b) => Math.abs(b.deltaHa) - Math.abs(a.deltaHa));

    return deltas.slice(0, 4);
  }, [isCompareMode, activeIndicator, annualStats, compareYearA, compareYearB]);

  // Allow closing the floating drawer with Escape key
  useEffect(() => {
    if (!isOpenMobile) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseMobile();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpenMobile, onCloseMobile]);

  return (
    <aside
      aria-label="Panel de filtros geoespaciales"
      className={`
        fixed inset-y-0 left-0 sm:top-14 sm:bottom-14 sm:left-3 z-30 w-80 sm:w-[336px] bg-[#EAE4D3]/95 backdrop-blur-md border border-[#6B8B78]/25 sm:rounded-2xl flex flex-col transition-all duration-300 shadow-[0_14px_38px_rgba(27,42,36,0.22)] font-['Plus_Jakarta_Sans',sans-serif]
        ${isOpenMobile ? 'translate-x-0 opacity-100 pointer-events-auto' : '-translate-x-[115%] opacity-0 pointer-events-none'}
      `}
    >
      {/* Sidebar Header */}
      <div className="px-4 py-3 border-b border-[#6B8B78]/15 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-[#355044] text-[#F4F1EA] flex items-center justify-center shadow-xs">
            <TreePine className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24] tracking-tight">
              Filtros Geoespaciales
            </h2>
            <p className="text-[11px] text-[#6B8B78]">Series multitemporales 2010–2025</p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onOpenMetadataModal}
            className="p-1.5 rounded-xl text-[#355044] hover:bg-[#D9D1B8] transition-colors"
            title="Ver fuentes y metodología"
            aria-label="Ver fuentes y metodología"
          >
            <Info className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            className="p-1.5 rounded-xl text-[#355044] hover:bg-[#D9D1B8] transition-colors"
            title="Cerrar panel de filtros (Esc)"
            aria-label="Cerrar panel"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* 1. Área de Análisis */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-[#1B2A24] flex items-center gap-2">
              <MapPin className="w-3.5 h-3.5 text-[#355044]" />
              <span>Región o municipio</span>
            </label>
            {selectedCode && selectedCode !== '15' && (
              <button
                onClick={() => onSelectMunicipality('15')}
                className="text-xs text-[#E0643A] hover:underline flex items-center gap-1 font-semibold"
              >
                <Maximize2 className="w-3 h-3" />
                <span>Todo el estado</span>
              </button>
            )}
          </div>

          {/* Search Input (Recessed Clay Well) */}
          <div className="relative rounded-2xl bg-[#F4F1EA] shadow-[inset_3px_3px_7px_rgba(107,139,120,0.18),inset_-3px_-3px_7px_rgba(255,255,255,0.85)] flex items-center">
            <Search className="w-4 h-4 text-[#6B8B78] absolute left-3.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filtra por nombre o clave INEGI (ej. Valle o 15110)..."
              className="w-full bg-transparent border-none pl-10 pr-20 py-2.5 text-xs text-[#1B2A24] placeholder-[#6B8B78]/70 focus:outline-none"
            />
            {municipalities.length > 0 && (
              <span className="absolute right-2.5 text-[10px] font-semibold bg-[#EAE4D3] text-[#355044] px-2 py-0.5 rounded-full tabular-nums">
                {filteredMunicipalities.length} de {municipalities.length}
              </span>
            )}
          </div>

          {/* Municipality Selector Dropdown / Quick list */}
          <div className="rounded-2xl bg-[#D9D1B8]/40 p-1.5 max-h-48 overflow-y-auto space-y-1 border border-[#6B8B78]/15">
            {/* Option: Entire State */}
            <button
              onClick={() => onSelectMunicipality('15')}
              className={`w-full text-left px-3 py-2.5 rounded-xl text-xs flex items-center justify-between transition-colors ${
                !selectedCode || selectedCode === '15'
                  ? 'bg-[#355044] text-[#F4F1EA] font-semibold shadow-sm'
                  : 'text-[#1B2A24] hover:bg-[#D9D1B8]'
              }`}
            >
              <div>
                <span className="block font-medium">Estado de México (Total)</span>
                <span className={`text-[10px] ${!selectedCode || selectedCode === '15' ? 'text-[#B9C8B2]' : 'text-[#6B8B78]'}`}>
                  125 municipios · 2,235,175 ha
                </span>
              </div>
              {(!selectedCode || selectedCode === '15') && <Check className="w-3.5 h-3.5 text-[#A3C962]" />}
            </button>

            {filteredMunicipalities.map((m) => {
              const isSelected = selectedCode === m.inegi_code;
              return (
                <button
                  key={m.inegi_code}
                  onClick={() => onSelectMunicipality(m.inegi_code)}
                  className={`w-full text-left px-3 py-2.5 rounded-xl text-xs flex items-center justify-between transition-colors ${
                    isSelected
                      ? 'bg-[#355044] text-[#F4F1EA] font-semibold shadow-sm'
                      : 'text-[#1B2A24] hover:bg-[#D9D1B8]'
                  }`}
                >
                  <div className="truncate pr-2">
                    <div className="flex items-center gap-1.5">
                      <span className="block truncate font-medium">{m.name}</span>
                    </div>
                    <span className={`text-[10px] tabular-nums ${isSelected ? 'text-[#B9C8B2]' : 'text-[#6B8B78]'}`}>
                      Clave {m.inegi_code} · {m.area_ha.toLocaleString('es-MX')} ha
                    </span>
                  </div>
                  {isSelected && <Check className="w-3.5 h-3.5 text-[#A3C962] shrink-0" />}
                </button>
              );
            })}
          </div>
        </section>

        {/* 2. Catálogo de Capas / Indicadores */}
        <section className="space-y-3">
          <label className="text-xs font-semibold text-[#1B2A24] flex items-center gap-2">
            <Layers className="w-3.5 h-3.5 text-[#355044]" />
            <span>Indicador satelital</span>
          </label>
          <div className="grid grid-cols-1 gap-2.5">
            <button
              onClick={() => onChangeIndicator('land_cover')}
              className={`p-3.5 rounded-2xl text-left transition-all ${
                activeIndicator === 'land_cover'
                  ? 'bg-[#355044] text-white shadow-[6px_10px_20px_rgba(27,42,36,0.18),inset_2px_2px_4px_rgba(185,200,178,0.25)]'
                  : 'bg-[#D9D1B8]/60 text-[#1B2A24] hover:bg-[#D9D1B8] shadow-sm'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="font-semibold text-xs flex items-center gap-2">
                  <span className={`w-2 h-2 rounded-full ${activeIndicator === 'land_cover' ? 'bg-[#A3C962]' : 'bg-[#355044]'}`} />
                  Cobertura y Uso del Suelo
                </span>
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${activeIndicator === 'land_cover' ? 'bg-[#D9D1B8] text-[#1B2A24]' : 'bg-[#B9C8B2] text-[#355044]'}`}>
                  MapBiomas Col. 1
                </span>
              </div>
              <p className={`text-xs leading-relaxed ${activeIndicator === 'land_cover' ? 'text-[#F4F1EA]/85' : 'text-[#6B8B78]'}`}>
                Clasificación temática de bosques templados, selvas, agricultura y cuerpos de agua a 30m.
              </p>
            </button>

            <button
              type="button"
              onClick={() => onChangeIndicator('tree_cover_loss')}
              className={`p-3.5 rounded-2xl text-left transition-all ${
                activeIndicator === 'tree_cover_loss'
                  ? 'bg-gradient-to-br from-[#EB7147] to-[#D95B30] text-white shadow-[6px_10px_20px_rgba(224,100,58,0.28),inset_2px_2px_5px_rgba(255,215,195,0.5)]'
                  : 'bg-[#D9D1B8]/60 text-[#1B2A24] hover:bg-[#D9D1B8] shadow-sm'
              }`}
              title="Pérdida bruta anual de cobertura arbórea (Hansen GFC v1.13, umbral ≥ 30%)"
            >
              <div className="flex items-center justify-between mb-1.5 gap-1">
                <span className="font-semibold text-xs flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      activeIndicator === 'tree_cover_loss' ? 'bg-white' : 'bg-[#E0643A]'
                    }`}
                  />
                  Pérdida de Cobertura Arbórea
                </span>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${
                    activeIndicator === 'tree_cover_loss'
                      ? 'bg-white/20 text-white'
                      : 'bg-[#F9DFD5] text-[#E0643A]'
                  }`}
                >
                  {isHansenReady
                    ? 'Hansen v1.13'
                    : isHansenUnavailable
                    ? 'No disponible'
                    : 'Hansen v1.13 · Pendiente'}
                </span>
              </div>
              <p className={`text-xs leading-relaxed ${activeIndicator === 'tree_cover_loss' ? 'text-white/90' : 'text-[#6B8B78]'}`}>
                Eventos anuales de pérdida bruta de dosel arbóreo (umbral mayor o igual al 30%, Hansen GFC v1.13).
              </p>
            </button>

            <button
              type="button"
              onClick={() => onChangeIndicator('fire_loss')}
              className={`p-3.5 rounded-2xl text-left transition-all ${
                activeIndicator === 'fire_loss'
                  ? 'bg-[#9E2F12] text-white shadow-[6px_10px_20px_rgba(158,47,18,0.28),inset_2px_2px_5px_rgba(255,215,195,0.4)]'
                  : 'bg-[#D9D1B8]/60 text-[#1B2A24] hover:bg-[#D9D1B8] shadow-sm'
              }`}
              title="Zonas incendiadas con pérdida de dosel arbóreo (UMD/GLAD v1.13, umbral ≥ 30%)"
            >
              <div className="flex items-center justify-between mb-1.5 gap-1">
                <span className="font-semibold text-xs flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      activeIndicator === 'fire_loss' ? 'bg-[#FEF08A]' : 'bg-[#9E2F12]'
                    }`}
                  />
                  Zonas Incendiadas (Fuego)
                </span>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${
                    activeIndicator === 'fire_loss'
                      ? 'bg-white/20 text-white'
                      : 'bg-[#F7D7CA] text-[#85230B]'
                  }`}
                >
                  {isFireLossReady ? 'UMD Fires v1.13' : 'UMD Fires · Pendiente'}
                </span>
              </div>
              <p className={`text-xs leading-relaxed ${activeIndicator === 'fire_loss' ? 'text-white/90' : 'text-[#6B8B78]'}`}>
                Píxeles exactos a 30 m donde la pérdida de cobertura arbórea (&ge; 30%) fue causada por incendios forestales.
              </p>
            </button>
          </div>
        </section>

        {/* 3. Selector Temporal (2010–2025) */}
        <section className={`space-y-3 ${isCompareMode ? 'opacity-70' : ''}`}>
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-[#1B2A24] flex items-center gap-2">
              <Calendar className="w-3.5 h-3.5 text-[#355044]" />
              <span>Año histórico (2010–2025)</span>
            </label>
            <span className="font-['Outfit',sans-serif] text-xs font-semibold text-white bg-[#E0643A] px-2.5 py-0.5 rounded-full tabular-nums">
              {isCompareMode ? `${compareYearA} vs ${compareYearB}` : selectedYear}
            </span>
          </div>

          <div className="space-y-2.5">
            {/* Quick 2010 / 2025 Toggles */}
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={isCompareMode}
                onClick={() => onChangeYear(2010)}
                className={`py-2 px-3 rounded-full text-xs font-semibold transition-all text-center disabled:cursor-not-allowed ${
                  !isCompareMode && selectedYear === 2010
                    ? 'bg-[#355044] text-white shadow-sm'
                    : 'bg-[#D9D1B8] text-[#1B2A24] hover:bg-[#B9C8B2]'
                }`}
              >
                2010 · Línea base
              </button>
              <button
                type="button"
                disabled={isCompareMode}
                onClick={() => onChangeYear(2025)}
                className={`py-2 px-3 rounded-full text-xs font-semibold transition-all text-center disabled:cursor-not-allowed ${
                  !isCompareMode && selectedYear === 2025
                    ? 'bg-[#355044] text-white shadow-sm'
                    : 'bg-[#D9D1B8] text-[#1B2A24] hover:bg-[#B9C8B2]'
                }`}
              >
                2025 · Reciente
              </button>
            </div>

            {/* 4x4 Interactive Year Matrix (2010–2025) */}
            <div className="grid grid-cols-4 gap-1.5 rounded-2xl bg-[#D9D1B8]/50 p-2 border border-[#6B8B78]/15">
              {years.map((y) => {
                const isActive = !isCompareMode && selectedYear === y;
                return (
                  <button
                    key={y}
                    type="button"
                    disabled={isCompareMode}
                    onClick={() => onChangeYear(y)}
                    className={`py-1.5 rounded-xl text-xs font-semibold tabular-nums transition-all disabled:cursor-not-allowed ${
                      isActive
                        ? 'bg-[#355044] text-[#F4F1EA] shadow-sm'
                        : 'text-[#1B2A24] hover:bg-[#D9D1B8]'
                    }`}
                  >
                    {y}
                  </button>
                );
              })}
            </div>
            <p className="text-[11px] text-[#6B8B78] leading-snug">
              {isCompareMode
                ? 'Modo Comparativo activo: selecciona Año A y Año B en el bloque inferior o desactiva el comparador.'
                : 'Cortes anuales oficiales validados (30 m). Periodo exclusivo 2010 a 2025.'}
            </p>
          </div>
        </section>

        {/* 4. Comparador Temporal */}
        <section className="rounded-3xl bg-[#D9D1B8]/40 border border-[#6B8B78]/15 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <SplitSquareHorizontal className="w-4 h-4 text-[#355044]" />
              <span className="text-xs font-semibold text-[#1B2A24]">Modo Comparativo</span>
            </div>
            <button
              type="button"
              onClick={() => onToggleCompare(!isCompareMode)}
              className={`px-3 py-1 rounded-full text-xs font-semibold transition-all ${
                isCompareMode
                  ? 'bg-[#E0643A] text-white shadow-sm'
                  : 'bg-[#D9D1B8] text-[#6B8B78] hover:text-[#1B2A24]'
              }`}
            >
              {isCompareMode ? 'Activado' : 'Desactivado'}
            </button>
          </div>

          {onToggleChangeHighlight && activeIndicator === 'land_cover' && (
            <div className="flex items-center justify-between pt-2 border-t border-[#6B8B78]/15">
              <div className="pr-2">
                <span className="text-xs font-medium text-[#1B2A24] block">Diferencia de cambios</span>
                <span className="text-[10px] text-[#6B8B78]">
                  Atenúa lo sin cambio y resalta solo píxeles modificados ({Math.min(compareYearA, compareYearB)}→{Math.max(compareYearA, compareYearB)})
                </span>
              </div>
              <button
                type="button"
                onClick={() => onToggleChangeHighlight(!isChangeHighlightActive)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition-all shrink-0 ${
                  isChangeHighlightActive
                    ? 'bg-[#355044] text-white shadow-sm'
                    : 'bg-[#D9D1B8] text-[#6B8B78] hover:text-[#1B2A24]'
                }`}
              >
                {isChangeHighlightActive ? 'Visible' : 'Oculto'}
              </button>
            </div>
          )}

          {isCompareMode && (
            <div className="space-y-3 pt-2 border-t border-[#6B8B78]/15">
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <label className="text-[11px] text-[#6B8B78] font-medium block mb-1">Año A (Izquierda)</label>
                  <select
                    value={compareYearA}
                    onChange={(e) => onChangeCompareYearA(Number(e.target.value))}
                    className="w-full bg-[#F4F1EA] border border-[#6B8B78]/20 rounded-xl px-2.5 py-1.5 text-xs text-[#1B2A24]"
                  >
                    {years.map((y) => (
                      <option key={y} value={y}>
                        {y}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-[#6B8B78] font-medium block mb-1">Año B (Derecha)</label>
                  <select
                    value={compareYearB}
                    onChange={(e) => onChangeCompareYearB(Number(e.target.value))}
                    className="w-full bg-[#F4F1EA] border border-[#6B8B78]/20 rounded-xl px-2.5 py-1.5 text-xs text-[#1B2A24]"
                  >
                    {years.map((y) => (
                      <option key={y} value={y}>
                        {y}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              {compareYearA >= compareYearB && (
                <div className="rounded-xl bg-[#F9DFD5]/80 border border-[#E0643A]/30 px-2.5 py-2 text-[11px] text-[#1B2A24] flex items-center justify-between gap-2">
                  <span>El Año A debe ser anterior al Año B.</span>
                  <button
                    type="button"
                    onClick={() => {
                      const nextA = compareYearA === compareYearB ? 2010 : Math.min(compareYearA, compareYearB);
                      const nextB = compareYearA === compareYearB ? 2025 : Math.max(compareYearA, compareYearB);
                      onChangeCompareYearA(nextA);
                      onChangeCompareYearB(nextB);
                    }}
                    className="text-[#E0643A] font-semibold hover:underline shrink-0"
                  >
                    Corregir
                  </button>
                </div>
              )}
              <p className="text-[11px] text-[#6B8B78] leading-relaxed">
                Desliza la manija central sobre el mapa para contrastar la cobertura de {compareYearA} y {compareYearB} a idéntica escala.
              </p>

              {detectedContrasts.length > 0 && (
                <div className="pt-2.5 border-t border-[#6B8B78]/15 space-y-2">
                  <span className="text-[11px] font-semibold text-[#1B2A24] block">
                    Contrastes detectados ({compareYearA} → {compareYearB})
                  </span>
                  <div className="space-y-1.5">
                    {detectedContrasts.map((item) => {
                      const sign = item.deltaHa >= 0 ? '+' : '';
                      return (
                        <div key={item.code} className="flex items-center justify-between text-xs gap-2">
                          <div className="flex items-center gap-2 min-w-0">
                            <span
                              className="w-2.5 h-2.5 rounded-full shrink-0 border border-[#1B2A24]/15"
                              style={{ backgroundColor: item.hex_color }}
                            />
                            <span className="truncate text-[#1B2A24]">{item.name_es}</span>
                          </div>
                          <span
                            className={`font-semibold tabular-nums shrink-0 ${
                              item.deltaHa >= 0 ? 'text-[#355044]' : 'text-[#E0643A]'
                            }`}
                          >
                            {sign}
                            {Math.round(item.deltaHa).toLocaleString('es-MX')} ha
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {/* Sidebar Footer */}
      <div className="p-4 border-t border-[#6B8B78]/15 bg-[#D9D1B8]/30 text-xs text-[#6B8B78] flex items-center justify-between">
        <span>PROBOSQUE · Edomex</span>
        <button
          onClick={onOpenMetadataModal}
          className="text-[#355044] hover:text-[#E0643A] font-semibold flex items-center gap-1 transition-colors"
        >
          <span>Metodología</span>
          <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </aside>
  );
};
