import React from 'react';
import {
  TreePine,
  SlidersHorizontal,
  BookOpen,
  Crosshair,
  PanelLeftClose,
  Map as MapIcon,
  BarChart3,
  Flame,
  Home,
} from 'lucide-react';

interface ViewerHeaderProps {
  onToggleSidebarMobile: () => void;
  isSidebarOpen?: boolean;
  onOpenMetadataModal: () => void;
  selectedMuniName: string;
  selectedMuniCode?: string;
  onResetStateView?: () => void;
  activeView?: 'map' | 'histograms' | 'fires';
  onChangeView?: (view: 'map' | 'histograms' | 'fires') => void;
}

export const ViewerHeader: React.FC<ViewerHeaderProps> = ({
  onToggleSidebarMobile,
  isSidebarOpen = false,
  onOpenMetadataModal,
  selectedMuniName,
  selectedMuniCode,
  onResetStateView,
  activeView = 'map',
  onChangeView,
}) => {
  return (
    <header className="min-h-[56px] bg-white border-b border-[#e6e9ec] px-3 sm:px-5 py-1.5 flex items-center justify-between gap-2 shrink-0 select-none z-30 shadow-[0_2px_8px_rgba(15,23,42,0.05)] font-sans">
      {/* Brand & Controls Toggle */}
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          onClick={onToggleSidebarMobile}
          aria-expanded={isSidebarOpen}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-[9px] border-[1.5px] text-xs font-bold transition-colors shrink-0 cursor-pointer ${
            isSidebarOpen
              ? 'bg-[#0F6938] border-[#0F6938] text-white'
              : 'bg-white border-[#D3D9E1] text-[#135f35] hover:bg-[#f0f8f0] hover:border-[#0F6938]'
          }`}
          title={isSidebarOpen ? 'Ocultar panel de filtros' : 'Abrir panel de filtros'}
          aria-label={isSidebarOpen ? 'Ocultar panel de control' : 'Abrir panel de control'}
        >
          {isSidebarOpen ? (
            <PanelLeftClose className="w-3.5 h-3.5" />
          ) : (
            <SlidersHorizontal className="w-3.5 h-3.5" />
          )}
          <span className="hidden sm:inline">Filtros</span>
        </button>

        <a href="/" className="flex items-center gap-2 min-w-0 hover:opacity-85 transition-opacity" title="Volver al inicio">
          <div className="w-8 h-8 rounded-[9px] bg-[#0F6938] text-white flex items-center justify-center shrink-0">
            <TreePine className="w-4 h-4" />
          </div>
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="text-sm font-black tracking-tight text-[#111827] shrink-0">
              PROB<span className="text-[#0F6938]">O</span>SQUE
            </span>
            <span className="text-xs text-[#475569] hidden sm:inline">·</span>
            <span className="text-xs font-semibold text-[#475569] truncate hidden sm:inline">
              Visor Forestal Multitemporal
            </span>
            <span className="hidden xl:inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#E6F2E4] text-[#0F6938] shrink-0">
              Estado de México · 2010–2025
            </span>
          </div>
        </a>
      </div>

      {/* Right Controls & Public Actions */}
      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
        {onChangeView && (
          <div
            role="tablist"
            aria-label="Modo de visualización del visor forestal"
            className="flex items-center gap-0.5 bg-[#edf0f3] p-0.5 rounded-[9px] border border-[#D3D9E1]"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeView === 'map'}
              aria-label="Mapa"
              onClick={() => onChangeView('map')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-[7px] text-xs font-bold transition-colors cursor-pointer ${
                activeView === 'map'
                  ? 'bg-[#0F6938] text-white shadow-xs'
                  : 'text-[#475569] hover:text-[#111827]'
              }`}
              title="Vista cartográfica interactiva"
            >
              <MapIcon className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Mapa</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeView === 'histograms'}
              aria-label="Histogramas"
              onClick={() => onChangeView('histograms')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-[7px] text-xs font-bold transition-colors cursor-pointer ${
                activeView === 'histograms'
                  ? 'bg-[#0F6938] text-white shadow-xs'
                  : 'text-[#475569] hover:text-[#111827]'
              }`}
              title="Vista de histogramas de avance y deterioro (2010–2025)"
            >
              <BarChart3 className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Histogramas</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeView === 'fires'}
              aria-label="Incendios"
              onClick={() => onChangeView('fires')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-[7px] text-xs font-bold transition-colors cursor-pointer ${
                activeView === 'fires'
                  ? 'bg-[#DC2626] text-white shadow-xs'
                  : 'text-[#475569] hover:text-[#111827]'
              }`}
              title="Monitoreo satelital de incendios forestales (UMD/GLAD v1.13 y NASA FIRMS)"
            >
              <Flame className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Incendios</span>
            </button>
          </div>
        )}

        <div className="hidden lg:flex items-center gap-1.5 px-3 py-1 bg-[#edf0f3] rounded-[9px] text-xs font-medium text-[#111827]">
          <span className="w-2 h-2 rounded-full bg-[#0F6938] shrink-0" />
          <span className="text-[#475569]">Territorio:</span>
          <strong className="text-[#111827] font-bold truncate max-w-[180px]">
            {selectedMuniName}
            {selectedMuniCode ? ` (${selectedMuniCode})` : ''}
          </strong>
        </div>

        <a
          href="/"
          className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white hover:bg-[#f0f8f0] hover:border-[#0F6938] text-xs font-bold text-[#135f35] transition-colors"
          title="Volver a la página de inicio"
        >
          <Home className="w-3.5 h-3.5" />
          <span>Inicio</span>
        </a>

        <button
          type="button"
          onClick={onOpenMetadataModal}
          aria-label="Metodología y Fuentes"
          className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white hover:bg-[#f0f8f0] hover:border-[#0F6938] text-xs font-bold text-[#135f35] transition-colors cursor-pointer"
        >
          <BookOpen className="w-3.5 h-3.5 text-[#0F6938]" />
          <span className="hidden lg:inline">Metodología y Fuentes</span>
        </button>

        {onResetStateView && (
          <button
            type="button"
            onClick={onResetStateView}
            aria-label="Centrar en Estado de México"
            className="flex items-center gap-1.5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] hover:bg-[#0B572E] px-3 py-1.5 text-xs font-bold text-white transition-colors cursor-pointer"
            title="Volver al encuadre completo del Estado de México"
          >
            <Crosshair className="w-3.5 h-3.5 text-[#80c28a]" />
            <span className="hidden md:inline">Centrar en Estado de México</span>
            <span className="hidden sm:inline md:hidden">Estado</span>
          </button>
        )}
      </div>
    </header>
  );
};
