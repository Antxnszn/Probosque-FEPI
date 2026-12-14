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
    <header className="h-12 bg-[#EAE4D3]/95 backdrop-blur-md border-b border-[#6B8B78]/20 px-3 sm:px-4 flex items-center justify-between shrink-0 select-none z-30 shadow-[0_2px_10px_rgba(27,42,36,0.04)] font-['Plus_Jakarta_Sans',sans-serif]">
      {/* Brand & Controls Toggle */}
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          onClick={onToggleSidebarMobile}
          aria-expanded={isSidebarOpen}
          className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-full text-xs font-semibold transition-colors shrink-0 ${
            isSidebarOpen
              ? 'bg-[#355044] text-[#F4F1EA] shadow-xs'
              : 'bg-[#D9D1B8] text-[#1B2A24] hover:bg-[#B9C8B2]'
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

        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-xl bg-[#355044] text-[#F4F1EA] flex items-center justify-center shrink-0 shadow-xs">
            <TreePine className="w-4 h-4" />
          </div>
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="font-['Outfit',sans-serif] text-sm font-semibold tracking-tight text-[#1B2A24] shrink-0">
              PROBOSQUE
            </span>
            <span className="text-xs text-[#6B8B78] hidden sm:inline">·</span>
            <span className="font-['Outfit',sans-serif] text-xs font-medium text-[#355044] truncate hidden sm:inline">
              Visor Forestal Multitemporal
            </span>
            <span className="hidden xl:inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#D9D1B8] text-[#355044] shrink-0">
              Estado de México · 2010–2025
            </span>
          </div>
        </div>
      </div>

      {/* Right Controls & Public Actions */}
      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
        {onChangeView && (
          <div
            role="tablist"
            aria-label="Modo de visualización del visor forestal"
            className="flex items-center gap-0.5 bg-[#D9D1B8] p-0.5 rounded-full"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeView === 'map'}
              aria-label="Mapa"
              onClick={() => onChangeView('map')}
              className={`flex items-center gap-1.5 px-2 sm:px-2.5 py-1 rounded-full text-xs font-semibold transition-colors ${
                activeView === 'map'
                  ? 'bg-[#355044] text-[#F4F1EA] shadow-xs'
                  : 'text-[#355044] hover:text-[#1B2A24]'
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
              className={`flex items-center gap-1.5 px-2 sm:px-2.5 py-1 rounded-full text-xs font-semibold transition-colors ${
                activeView === 'histograms'
                  ? 'bg-[#E0643A] text-white shadow-xs'
                  : 'text-[#355044] hover:text-[#1B2A24]'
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
              className={`flex items-center gap-1.5 px-2 sm:px-2.5 py-1 rounded-full text-xs font-semibold transition-colors ${
                activeView === 'fires'
                  ? 'bg-[#9E2F12] text-white shadow-xs'
                  : 'text-[#355044] hover:text-[#1B2A24]'
              }`}
              title="Monitoreo satelital de incendios forestales (UMD/GLAD v1.13 y NASA FIRMS)"
            >
              <Flame className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Incendios</span>
            </button>
          </div>
        )}

        <div className="hidden lg:flex items-center gap-1.5 px-3 py-1 bg-[#D9D1B8]/80 rounded-full text-xs font-medium text-[#1B2A24]">
          <span className="w-2 h-2 rounded-full bg-[#A3C962] shrink-0" />
          <span className="text-[#6B8B78]">Territorio:</span>
          <strong className="text-[#1B2A24] font-semibold truncate max-w-[180px]">
            {selectedMuniName}
            {selectedMuniCode ? ` (${selectedMuniCode})` : ''}
          </strong>
        </div>

        <button
          type="button"
          onClick={onOpenMetadataModal}
          aria-label="Metodología y Fuentes"
          className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-full bg-[#D9D1B8] hover:bg-[#B9C8B2] text-xs font-medium text-[#1B2A24] transition-colors"
        >
          <BookOpen className="w-3.5 h-3.5 text-[#355044]" />
          <span className="hidden lg:inline">Metodología y Fuentes</span>
        </button>

        {onResetStateView && (
          <button
            type="button"
            onClick={onResetStateView}
            aria-label="Centrar en Estado de México"
            className="flex items-center gap-1.5 rounded-full bg-[#355044] hover:bg-[#1B2A24] px-2.5 sm:px-3 py-1.5 text-xs font-semibold text-[#F4F1EA] transition-colors"
            title="Volver al encuadre completo del Estado de México"
          >
            <Crosshair className="w-3.5 h-3.5 text-[#A3C962]" />
            <span className="hidden md:inline">Centrar en Estado de México</span>
            <span className="hidden sm:inline md:hidden">Estado</span>
          </button>
        )}
      </div>
    </header>
  );
};
