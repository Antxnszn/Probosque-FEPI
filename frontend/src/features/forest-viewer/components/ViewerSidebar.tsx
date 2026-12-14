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
        fixed inset-y-0 left-0 sm:top-14 sm:bottom-14 sm:left-3 z-30 w-80 sm:w-[336px] bg-[#FCFCFE]/95 backdrop-blur-md border border-[#D3D9E1] sm:rounded-[12px] flex flex-col transition-all duration-300 shadow-[0_4px_12px_rgba(15,23,42,0.12)] font-sans
        ${isOpenMobile ? 'translate-x-0 opacity-100 pointer-events-auto' : '-translate-x-[115%] opacity-0 pointer-events-none'}
      `}
    >
      {/* Sidebar Header */}
      <div className="px-4 py-3 border-b border-[#D3D9E1] flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-[#0F6938] text-[#F4F8F9] flex items-center justify-center shadow-xs">
            <TreePine className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-sans text-sm font-semibold text-[#111827] tracking-tight">
              Filtros Geoespaciales
            </h2>
            <p className="text-[11px] text-[#475569]">Series multitemporales 2010–2025</p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onOpenMetadataModal}
            className="p-1.5 rounded-xl text-[#0F6938] hover:bg-[#edf0f3] transition-colors"
            title="Ver fuentes y metodología"
            aria-label="Ver fuentes y metodología"
          >
            <Info className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            className="p-1.5 rounded-xl text-[#0F6938] hover:bg-[#edf0f3] transition-colors"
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
            <label className="text-xs font-semibold text-[#111827] flex items-center gap-2">
              <MapPin className="w-3.5 h-3.5 text-[#0F6938]" />
              <span>Región o municipio</span>
            </label>
            {selectedCode && selectedCode !== '15' && (
              <button
                onClick={() => onSelectMunicipality('15')}
                className="text-xs text-[#0F6938] hover:underline flex items-center gap-1 font-semibold"
              >
                <Maximize2 className="w-3 h-3" />
                <span>Todo el estado</span>
              </button>
            )}
          </div>

          {/* Search Input (Recessed Clay Well) */}
          <div className="relative rounded-[12px] bg-[#F4F8F9] border-[1.5px] border-[#aeb8c6] flex items-center">
            <Search className="w-4 h-4 text-[#475569] absolute left-3.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filtra por nombre o clave INEGI (ej. Valle o 15110)..."
              className="w-full bg-transparent border-none pl-10 pr-20 py-2.5 text-xs text-[#111827] placeholder-[#475569]/70 focus:outline-none"
            />
            {municipalities.length > 0 && (
              <span className="absolute right-2.5 text-[10px] font-semibold bg-[#FCFCFE] text-[#0F6938] px-2 py-0.5 rounded-full tabular-nums">
                {filteredMunicipalities.length} de {municipalities.length}
              </span>
            )}
          </div>

          {/* Municipality Selector Dropdown / Quick list */}
          <div className="rounded-[12px] bg-[#edf0f3]/40 p-1.5 max-h-48 overflow-y-auto space-y-1 border border-[#D3D9E1]">
            {/* Option: Entire State */}
            <button
              onClick={() => onSelectMunicipality('15')}
              className={`w-full text-left px-3 py-2.5 rounded-xl text-xs flex items-center justify-between transition-colors ${
                !selectedCode || selectedCode === '15'
                  ? 'bg-[#0F6938] text-[#F4F8F9] font-semibold shadow-sm'
                  : 'text-[#111827] hover:bg-[#edf0f3]'
              }`}
            >
              <div>
                <span className="block font-medium">Estado de México (Total)</span>
                <span className={`text-[10px] ${!selectedCode || selectedCode === '15' ? 'text-[#E6F2E4]' : 'text-[#475569]'}`}>
                  125 municipios · 2,235,175 ha
                </span>
              </div>
              {(!selectedCode || selectedCode === '15') && <Check className="w-3.5 h-3.5 text-[#80c28a]" />}
            </button>

            {filteredMunicipalities.map((m) => {
              const isSelected = selectedCode === m.inegi_code;
              return (
                <button
                  key={m.inegi_code}
                  onClick={() => onSelectMunicipality(m.inegi_code)}
                  className={`w-full text-left px-3 py-2.5 rounded-xl text-xs flex items-center justify-between transition-colors ${
                    isSelected
                      ? 'bg-[#0F6938] text-[#F4F8F9] font-semibold shadow-sm'
                      : 'text-[#111827] hover:bg-[#edf0f3]'
                  }`}
                >
                  <div className="truncate pr-2">
                    <div className="flex items-center gap-1.5">
                      <span className="block truncate font-medium">{m.name}</span>
                    </div>
                    <span className={`text-[10px] tabular-nums ${isSelected ? 'text-[#E6F2E4]' : 'text-[#475569]'}`}>
                      Clave {m.inegi_code} · {m.area_ha.toLocaleString('es-MX')} ha
                    </span>
                  </div>
                  {isSelected && <Check className="w-3.5 h-3.5 text-[#80c28a] shrink-0" />}
                </button>
              );
            })}
          </div>
        </section>

        {/* 2. Catálogo de Capas / Indicadores */}
        <section className="space-y-3">
          <label className="text-xs font-semibold text-[#111827] flex items-center gap-2">
            <Layers className="w-3.5 h-3.5 text-[#0F6938]" />
            <span>Indicador satelital</span>
          </label>
          <div className="grid grid-cols-1 gap-2.5">
            <button
              onClick={() => onChangeIndicator('land_cover')}
              className={`p-3.5 rounded-[12px] text-left transition-all ${
                activeIndicator === 'land_cover'
                  ? 'bg-[#0F6938] text-white shadow-sm'
                  : 'bg-[#edf0f3]/60 text-[#111827] hover:bg-[#edf0f3] shadow-sm'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="font-semibold text-xs flex items-center gap-2">
                  <span className={`w-2 h-2 rounded-full ${activeIndicator === 'land_cover' ? 'bg-[#0F6938]' : 'bg-[#0F6938]'}`} />
                  Cobertura y Uso del Suelo
                </span>
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${activeIndicator === 'land_cover' ? 'bg-[#edf0f3] text-[#111827]' : 'bg-[#E6F2E4] text-[#0F6938]'}`}>
                  MapBiomas Col. 1
                </span>
              </div>
              <p className={`text-xs leading-relaxed ${activeIndicator === 'land_cover' ? 'text-[#F4F8F9]/85' : 'text-[#475569]'}`}>
                Clasificación temática de bosques templados, selvas, agricultura y cuerpos de agua a 30m.
              </p>
            </button>

            <button
              type="button"
              onClick={() => onChangeIndicator('tree_cover_loss')}
              className={`p-3.5 rounded-[12px] text-left transition-all ${
                activeIndicator === 'tree_cover_loss'
                  ? 'bg-[#DC2626] text-white shadow-sm'
                  : 'bg-[#edf0f3]/60 text-[#111827] hover:bg-[#edf0f3] shadow-sm'
              }`}
              title="Pérdida bruta anual de cobertura arbórea (Hansen GFC v1.13, umbral ≥ 30%)"
            >
              <div className="flex items-center justify-between mb-1.5 gap-1">
                <span className="font-semibold text-xs flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      activeIndicator === 'tree_cover_loss' ? 'bg-white' : 'bg-[#DC2626]'
                    }`}
                  />
                  Pérdida de Cobertura Arbórea
                </span>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${
                    activeIndicator === 'tree_cover_loss'
                      ? 'bg-white/20 text-white'
                      : 'bg-[#FDE8E8] text-[#DC2626]'
                  }`}
                >
                  {isHansenReady
                    ? 'Hansen v1.13'
                    : isHansenUnavailable
                    ? 'No disponible'
                    : 'Hansen v1.13 · Pendiente'}
                </span>
              </div>
              <p className={`text-xs leading-relaxed ${activeIndicator === 'tree_cover_loss' ? 'text-white/90' : 'text-[#475569]'}`}>
                Eventos anuales de pérdida bruta de dosel arbóreo (umbral mayor o igual al 30%, Hansen GFC v1.13).
              </p>
            </button>

            <button
              type="button"
              onClick={() => onChangeIndicator('fire_loss')}
              className={`p-3.5 rounded-[12px] text-left transition-all ${
                activeIndicator === 'fire_loss'
                  ? 'bg-[#9E2F12] text-white shadow-sm'
                  : 'bg-[#edf0f3]/60 text-[#111827] hover:bg-[#edf0f3] shadow-sm'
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
              <p className={`text-xs leading-relaxed ${activeIndicator === 'fire_loss' ? 'text-white/90' : 'text-[#475569]'}`}>
                Píxeles exactos a 30 m donde la pérdida de cobertura arbórea (&ge; 30%) fue causada por incendios forestales.
              </p>
            </button>
          </div>
        </section>

        {/* 3. Selector Temporal (2010–2025) */}
        <section className={`space-y-3 ${isCompareMode ? 'opacity-70' : ''}`}>
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-[#111827] flex items-center gap-2">
              <Calendar className="w-3.5 h-3.5 text-[#0F6938]" />
              <span>Año histórico (2010–2025)</span>
            </label>
            <span className="font-sans text-xs font-semibold text-white bg-[#0F6938] px-2.5 py-0.5 rounded-full tabular-nums">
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
                    ? 'bg-[#0F6938] text-white shadow-sm'
                    : 'bg-[#edf0f3] text-[#111827] hover:bg-[#E6F2E4]'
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
                    ? 'bg-[#0F6938] text-white shadow-sm'
                    : 'bg-[#edf0f3] text-[#111827] hover:bg-[#E6F2E4]'
                }`}
              >
                2025 · Reciente
              </button>
            </div>

            {/* 4x4 Interactive Year Matrix (2010–2025) */}
            <div className="grid grid-cols-4 gap-1.5 rounded-[12px] bg-[#edf0f3]/50 p-2 border border-[#D3D9E1]">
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
                        ? 'bg-[#0F6938] text-[#F4F8F9] shadow-sm'
                        : 'text-[#111827] hover:bg-[#edf0f3]'
                    }`}
                  >
                    {y}
                  </button>
                );
              })}
            </div>
            <p className="text-[11px] text-[#475569] leading-snug">
              {isCompareMode
                ? 'Modo Comparativo activo: selecciona Año A y Año B en el bloque inferior o desactiva el comparador.'
                : 'Cortes anuales oficiales validados (30 m). Periodo exclusivo 2010 a 2025.'}
            </p>
          </div>
        </section>

        {/* 4. Comparador Temporal */}
        <section className="rounded-[12px] bg-[#edf0f3]/40 border border-[#D3D9E1] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <SplitSquareHorizontal className="w-4 h-4 text-[#0F6938]" />
              <span className="text-xs font-semibold text-[#111827]">Modo Comparativo</span>
            </div>
            <button
              type="button"
              onClick={() => onToggleCompare(!isCompareMode)}
              className={`px-3 py-1 rounded-full text-xs font-semibold transition-all ${
                isCompareMode
                  ? 'bg-[#0F6938] text-white shadow-sm'
                  : 'bg-[#edf0f3] text-[#475569] hover:text-[#111827]'
              }`}
            >
              {isCompareMode ? 'Activado' : 'Desactivado'}
            </button>
          </div>

          {onToggleChangeHighlight && activeIndicator === 'land_cover' && (
            <div className="flex items-center justify-between pt-2 border-t border-[#D3D9E1]">
              <div className="pr-2">
                <span className="text-xs font-medium text-[#111827] block">Diferencia de cambios</span>
                <span className="text-[10px] text-[#475569]">
                  Atenúa lo sin cambio y resalta solo píxeles modificados ({Math.min(compareYearA, compareYearB)}→{Math.max(compareYearA, compareYearB)})
                </span>
              </div>
              <button
                type="button"
                onClick={() => onToggleChangeHighlight(!isChangeHighlightActive)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition-all shrink-0 ${
                  isChangeHighlightActive
                    ? 'bg-[#0F6938] text-white shadow-sm'
                    : 'bg-[#edf0f3] text-[#475569] hover:text-[#111827]'
                }`}
              >
                {isChangeHighlightActive ? 'Visible' : 'Oculto'}
              </button>
            </div>
          )}

          {isCompareMode && (
            <div className="space-y-3 pt-2 border-t border-[#D3D9E1]">
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <label className="text-[11px] text-[#475569] font-medium block mb-1">Año A (Izquierda)</label>
                  <select
                    value={compareYearA}
                    onChange={(e) => onChangeCompareYearA(Number(e.target.value))}
                    className="w-full bg-[#F4F8F9] border border-[#D3D9E1] rounded-xl px-2.5 py-1.5 text-xs text-[#111827]"
                  >
                    {years.map((y) => (
                      <option key={y} value={y}>
                        {y}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-[#475569] font-medium block mb-1">Año B (Derecha)</label>
                  <select
                    value={compareYearB}
                    onChange={(e) => onChangeCompareYearB(Number(e.target.value))}
                    className="w-full bg-[#F4F8F9] border border-[#D3D9E1] rounded-xl px-2.5 py-1.5 text-xs text-[#111827]"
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
                <div className="rounded-xl bg-[#FDE8E8]/80 border border-[#DC2626]/30 px-2.5 py-2 text-[11px] text-[#111827] flex items-center justify-between gap-2">
                  <span>El Año A debe ser anterior al Año B.</span>
                  <button
                    type="button"
                    onClick={() => {
                      const nextA = compareYearA === compareYearB ? 2010 : Math.min(compareYearA, compareYearB);
                      const nextB = compareYearA === compareYearB ? 2025 : Math.max(compareYearA, compareYearB);
                      onChangeCompareYearA(nextA);
                      onChangeCompareYearB(nextB);
                    }}
                    className="text-[#0F6938] font-bold hover:underline shrink-0"
                  >
                    Corregir
                  </button>
                </div>
              )}
              <p className="text-[11px] text-[#475569] leading-relaxed">
                Desliza la manija central sobre el mapa para contrastar la cobertura de {compareYearA} y {compareYearB} a idéntica escala.
              </p>

              {detectedContrasts.length > 0 && (
                <div className="pt-2.5 border-t border-[#D3D9E1] space-y-2">
                  <span className="text-[11px] font-semibold text-[#111827] block">
                    Contrastes detectados ({compareYearA} → {compareYearB})
                  </span>
                  <div className="space-y-1.5">
                    {detectedContrasts.map((item) => {
                      const sign = item.deltaHa >= 0 ? '+' : '';
                      return (
                        <div key={item.code} className="flex items-center justify-between text-xs gap-2">
                          <div className="flex items-center gap-2 min-w-0">
                            <span
                              className="w-2.5 h-2.5 rounded-full shrink-0 border border-[#111827]/15"
                              style={{ backgroundColor: item.hex_color }}
                            />
                            <span className="truncate text-[#111827]">{item.name_es}</span>
                          </div>
                          <span
                            className={`font-semibold tabular-nums shrink-0 ${
                              item.deltaHa >= 0 ? 'text-[#0F6938]' : 'text-[#DC2626]'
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
      <div className="p-4 border-t border-[#D3D9E1] bg-[#edf0f3]/30 text-xs text-[#475569] flex items-center justify-between">
        <span>PROBOSQUE · Edomex</span>
        <button
          onClick={onOpenMetadataModal}
          className="text-[#0F6938] hover:text-[#0B572E] font-semibold flex items-center gap-1 transition-colors"
        >
          <span>Metodología</span>
          <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </aside>
  );
};
