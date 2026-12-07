import React from 'react';
import { TreePine, Menu, BookOpen, Crosshair } from 'lucide-react';

interface ViewerHeaderProps {
  onToggleSidebarMobile: () => void;
  onOpenMetadataModal: () => void;
  selectedMuniName: string;
  selectedMuniCode?: string;
  onResetStateView?: () => void;
}

export const ViewerHeader: React.FC<ViewerHeaderProps> = ({
  onToggleSidebarMobile,
  onOpenMetadataModal,
  selectedMuniName,
  selectedMuniCode,
  onResetStateView,
}) => {
  return (
    <header className="h-20 bg-[#EAE4D3]/90 backdrop-blur-md border-b border-[#6B8B78]/20 px-4 sm:px-6 flex items-center justify-between shrink-0 select-none z-20 shadow-[0_4px_16px_rgba(27,42,36,0.03)] font-['Plus_Jakarta_Sans',sans-serif]">
      {/* Brand & Title */}
      <div className="flex items-center gap-3.5">
        <button
          onClick={onToggleSidebarMobile}
          className="p-2.5 rounded-2xl bg-[#D9D1B8] text-[#1B2A24] hover:bg-[#B9C8B2] lg:hidden transition-colors shadow-sm"
          title="Abrir panel de control"
          aria-label="Abrir panel de control"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-[#355044] text-[#F4F1EA] flex items-center justify-center shadow-[4px_6px_14px_rgba(27,42,36,0.18),inset_2px_2px_4px_rgba(185,200,178,0.3),inset_-2px_-3px_5px_rgba(15,25,21,0.5)]">
            <TreePine className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-['Outfit',sans-serif] text-lg font-semibold tracking-tight text-[#1B2A24]">
                PROBOSQUE
              </span>
              <span className="text-xs text-[#6B8B78]">·</span>
              <span className="font-['Outfit',sans-serif] text-sm font-normal text-[#355044]">
                Visor Forestal Multitemporal
              </span>
              <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#D9D1B8] text-[#355044]">
                Estado de México
              </span>
            </div>
            <p className="text-xs text-[#6B8B78] hidden sm:block">
              Consulta pública territorial · 125 municipios · Serie histórica 2010–2025
            </p>
          </div>
        </div>
      </div>

      {/* Right Controls & Public Actions */}
      <div className="flex items-center gap-2.5 sm:gap-3">
        <div className="hidden md:flex items-center gap-2 px-3.5 py-1.5 bg-[#D9D1B8] rounded-full text-xs font-medium text-[#1B2A24] shadow-[inset_1px_1px_2px_rgba(255,255,255,0.7),inset_-1px_-1px_2px_rgba(107,139,120,0.18)]">
          <span className="w-2 h-2 rounded-full bg-[#A3C962]" />
          <span className="text-[#6B8B78]">Territorio:</span>
          <strong className="text-[#1B2A24] font-semibold">
            {selectedMuniName}
            {selectedMuniCode ? ` (${selectedMuniCode})` : ''}
          </strong>
        </div>

        <button
          onClick={onOpenMetadataModal}
          aria-label="Metodología y Fuentes"
          className="flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-[#D9D1B8] hover:bg-[#B9C8B2] text-xs font-medium text-[#1B2A24] shadow-[4px_6px_12px_rgba(27,42,36,0.06),-2px_-2px_6px_rgba(255,255,255,0.7),inset_1px_1px_3px_rgba(255,255,255,0.6)] transition-all"
        >
          <BookOpen className="w-3.5 h-3.5 text-[#355044]" />
          <span className="hidden sm:inline">Metodología y Fuentes</span>
        </button>

        {onResetStateView && (
          <button
            onClick={onResetStateView}
            className="flex items-center gap-1.5 rounded-full bg-[#355044] hover:bg-[#1B2A24] px-4 py-2 text-xs font-semibold text-[#F4F1EA] shadow-[6px_10px_20px_rgba(27,42,36,0.22),inset_1px_1px_3px_rgba(185,200,178,0.25)] hover:-translate-y-0.5 transition-all"
            title="Volver al encuadre completo del Estado de México"
          >
            <Crosshair className="w-3.5 h-3.5 text-[#A3C962]" />
            <span className="hidden sm:inline">Centrar en Estado de México</span>
            <span className="sm:hidden">Estado</span>
          </button>
        )}
      </div>
    </header>
  );
};
