import React, { useEffect } from 'react';
import { X, Database, BookOpen, Layers, Globe, ShieldCheck, ExternalLink, Flame } from 'lucide-react';
import type { ForestMetadata } from '../types/forest';

interface SourceMetadataModalProps {
  isOpen: boolean;
  onClose: () => void;
  metadata: ForestMetadata | null;
}

export const SourceMetadataModal: React.FC<SourceMetadataModalProps> = ({ isOpen, onClose, metadata }) => {
  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const mapbiomas = metadata?.sources?.mapbiomas_mexico;
  const hansen = metadata?.sources?.hansen_gfc;
  const umdFire = metadata?.sources?.umd_fire_loss;
  const firms = metadata?.sources?.nasa_firms;
  const inegi = metadata?.sources?.inegi_marco_geoestadistico || metadata?.sources?.inegi_mg;
  const esri = metadata?.sources?.esri_basemaps;
  const groupingVersion = metadata?.forest_grouping_version || 'probosque-v1.0';
  const mvpRange = mapbiomas ? `${mapbiomas.mvp_first_year}–${mapbiomas.mvp_last_year}` : '2010–2025';
  const fullRange = mapbiomas ? `${mapbiomas.first_year}–${mapbiomas.last_year}` : '1985–2025';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#1B2A24]/60 backdrop-blur-sm animate-fadeIn font-['Plus_Jakarta_Sans',sans-serif]"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="source-metadata-modal-title"
        className="relative w-full max-w-3xl max-h-[90vh] bg-[#F4F1EA] border border-[#6B8B78]/25 rounded-[32px] shadow-[0_20px_50px_rgba(27,42,36,0.25)] flex flex-col overflow-hidden text-[#1B2A24]"
      >
        {/* Modal Header */}
        <div className="p-5 sm:p-6 border-b border-[#6B8B78]/20 flex items-center justify-between bg-[#EAE4D3]">
          <div className="flex items-center gap-3.5">
            <div className="w-10 h-10 rounded-2xl bg-[#355044] text-[#F4F1EA] flex items-center justify-center shadow-sm">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <h2
                id="source-metadata-modal-title"
                className="font-['Outfit',sans-serif] text-lg font-semibold text-[#1B2A24]"
              >
                Fuentes Científicas, Metodología y Licencias
              </h2>
              <p className="text-xs text-[#6B8B78]">
                Visor Forestal Multitemporal del Estado de México · Versión metodológica {metadata?.methodology_version || 'PROBOSQUE-VF-1.0'}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-[#355044] hover:bg-[#D9D1B8] transition-colors"
            aria-label="Cerrar modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Content */}
        <div className="flex-1 overflow-y-auto p-5 sm:p-7 space-y-5 text-xs text-[#1B2A24]">
          {/* Section 1: MapBiomas */}
          <div className="rounded-2xl bg-[#EAE4D3] p-5 space-y-3 shadow-inner">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2.5">
                <Database className="w-4 h-4 text-[#355044]" />
                <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                  MapBiomas México · Colección {mapbiomas?.collection_version || '1.0'}
                </h3>
              </div>
              <span className="text-[11px] font-semibold bg-[#B9C8B2] text-[#1B2A24] px-2.5 py-0.5 rounded-full">
                {mapbiomas?.license || 'CC BY 4.0'}
              </span>
            </div>
            <p className="text-[#6B8B78] leading-relaxed text-xs">
              Mosaicos satelitales anuales clasificados de cobertura y uso del suelo generados a partir de sensores Landsat ({mapbiomas?.resolution_m || 30} m de resolución) en sus 17 categorías oficiales.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs pt-2 border-t border-[#6B8B78]/15">
              <div>
                <strong className="text-[#355044]">Resolución espacial:</strong> {mapbiomas?.resolution_m || 30} metros por píxel
              </div>
              <div>
                <strong className="text-[#355044]">Alcance temporal:</strong> {fullRange} (Serie comparable visor: {mvpRange})
              </div>
              <div className="sm:col-span-2">
                <strong className="text-[#355044]">Cita oficial:</strong>{' '}
                <span className="text-[#6B8B78]">
                  {mapbiomas?.citation || 'Iniciativa MapBiomas México, Colección 1.0 de la Cobertura y Uso del Suelo (1985-2025), https://mexico.mapbiomas.org'}
                </span>
              </div>
            </div>
            {mapbiomas?.methodology_url && (
              <a
                href={mapbiomas.methodology_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-[#355044] hover:text-[#E0643A] font-semibold transition-colors"
              >
                <span>Consultar metodología oficial MapBiomas México</span>
                <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>

          {/* Section 2: Institutional Forest Policy */}
          <div className="rounded-2xl bg-[#EAE4D3] p-5 space-y-2.5 shadow-inner border border-[#355044]/15">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="w-4 h-4 text-[#355044]" />
                <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                  Criterio de Cobertura Forestal Aprobada ({groupingVersion})
                </h3>
              </div>
              <span className="text-[11px] font-semibold bg-[#D9D1B8] text-[#355044] px-2.5 py-0.5 rounded-full">
                Política Institucional PROBOSQUE
              </span>
            </div>
            <p className="text-[#6B8B78] leading-relaxed text-xs">
              {metadata?.methodological_decision ||
                'La agrupación Cobertura Forestal Aprobada suma cuatro categorías oficiales: Bosque templado (88), Selva seca (89), Bosque húmedo tropical (3) y Plantación forestal (9).'}
            </p>
            <p className="text-[#1B2A24] leading-relaxed text-xs bg-[#F4F1EA] p-3 rounded-xl">
              <strong>Distinción científica obligatoria:</strong> Las clases 88, 89 y 3 corresponden a bosque nativo natural, mientras que la clase 9 corresponde a plantaciones forestales comerciales o inducidas (no nativas) y se desglosa por separado. Asimismo, la clase 27 (<em>No observado</em>) reporta de manera transparente las hectáreas con persistencia de nubes o sombras sin asumirlas como pérdida o ganancia forestal.
            </p>
          </div>

          {/* Section 3: Hansen GFC */}
          <div className="rounded-2xl bg-[#EAE4D3] p-5 space-y-3 shadow-inner">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2.5">
                <Database className="w-4 h-4 text-[#E0643A]" />
                <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                  Hansen Global Forest Change ({hansen?.collection_version || 'v1.13'})
                </h3>
              </div>
              <span className="text-[11px] font-semibold bg-[#F9DFD5] text-[#E0643A] px-2.5 py-0.5 rounded-full">
                {hansen?.license || 'CC BY 4.0'}
              </span>
            </div>
            <p className="text-[#6B8B78] leading-relaxed text-xs">
              Monitoreo satelital global elaborado por la Universidad de Maryland (UMD / GLAD) y Google. Registra eventos anuales de pérdida bruta de cobertura arbórea como un indicador independiente.
            </p>
            <div className="rounded-xl bg-[#F9DFD5]/70 p-3 text-xs text-[#E0643A] leading-relaxed border border-[#E0643A]/20">
              <strong>Descargo científico (RN-05 / RN-06):</strong> La pérdida bruta de dosel arbóreo (umbral de copa mayor o igual al 30%) mide perturbaciones del dosel —incluyendo incendios superficiales, podas de saneamiento o aprovechamientos autorizados— y no equivale automáticamente a deforestación neta ni a cambio definitivo de uso del suelo. Sus cifras jamás se suman ni restan directamente con el stock anual de MapBiomas.
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs pt-1 border-t border-[#6B8B78]/15">
              <div>
                <strong className="text-[#355044]">Umbral de dosel de referencia:</strong> Mayor o igual al 30%
              </div>
              <div>
                <strong className="text-[#355044]">Cita científica:</strong> {hansen?.citation || 'Hansen et al. (2013) Science 342: 850–53'}
              </div>
            </div>
          </div>

          {/* Section 3B: Wildfires — UMD/GLAD Fire Loss & NASA FIRMS Thermal Anomalies */}
          <div className="rounded-2xl bg-[#EAE4D3] p-5 space-y-3 shadow-inner">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2.5">
                <Flame className="w-4 h-4 text-[#B8431D]" />
                <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                  Incendios Forestales: UMD/GLAD ({umdFire?.collection_version || 'v1.13'}) y NASA FIRMS
                </h3>
              </div>
              <span className="text-[11px] font-semibold bg-[#F9DFD5] text-[#B8431D] px-2.5 py-0.5 rounded-full">
                {umdFire?.license || 'CC BY 4.0'} · Dominio Público NASA
              </span>
            </div>
            <p className="text-[#6B8B78] leading-relaxed text-xs">
              La vista de incendios integra dos escalas complementarias y estrictamente separadas: (1) la serie histórica anual 2010–2025 de <strong>pérdida de dosel arbóreo causada directamente por incendios</strong> a 30 m (UMD/GLAD, Tyukavina et al., 2022, alineada sobre Hansen GFC v1.13), y (2) el monitoreo cuasi en tiempo real (24 h, 48 h y 7 días) de <strong>anomalías térmicas satelitales</strong> ({firms?.product || 'VIIRS 375 m NOAA-20/21/S-NPP y MODIS C6.1 1 km'}) recortadas espacialmente con los 125 polígonos municipales oficiales del INEGI, acompañado de telemetría meteorológica superficial de Open-Meteo.
            </p>
            <div className="rounded-xl bg-[#F4F1EA] p-3 text-xs text-[#1B2A24] leading-relaxed">
              <strong>Distinción científica obligatoria:</strong> Un punto de calor satelital (NASA FIRMS) mide radiación infrarroja activa al paso del sensor y puede originarse en incendio forestal, quema agropecuaria o actividad industrial; no equivale por sí mismo a superficie forestal siniestrada oficial. A su vez, el indicador UMD/GLAD mide apertura de dosel (&ge; 30%) por fuego y no incluye incendios superficiales de sotobosque que conservaron el dosel vivo.
            </div>
          </div>

          {/* Section 4: INEGI & Esri Basemaps */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-2xl bg-[#EAE4D3] p-4 space-y-2.5 shadow-inner">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Layers className="w-4 h-4 text-[#355044]" />
                  <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                    INEGI Marco Geoestadístico ({inegi?.collection_version || 'Diciembre 2023'})
                  </h3>
                </div>
              </div>
              <span className="inline-block text-[10px] font-semibold bg-[#B9C8B2] text-[#1B2A24] px-2 py-0.5 rounded-full">
                {inegi?.license || 'Términos de Libre Uso MX / Datos Abiertos'}
              </span>
              <p className="text-[#6B8B78] leading-relaxed text-xs">
                Delimitación oficial del Estado de México (clave 15) y sus {metadata?.municipalities_count || 125} municipios (claves 15001 a 15125). Cita: {inegi?.citation || 'INEGI, Marco Geoestadístico, diciembre 2023'}.
              </p>
            </div>

            <div className="rounded-2xl bg-[#EAE4D3] p-4 space-y-2.5 shadow-inner">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Globe className="w-4 h-4 text-[#355044]" />
                  <h3 className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24]">
                    Mapas Base · Esri ArcGIS Online
                  </h3>
                </div>
              </div>
              <span className="inline-block text-[10px] font-semibold bg-[#D9D1B8] text-[#355044] px-2 py-0.5 rounded-full">
                {esri?.license || 'Esri Master License Agreement / ODbL'}
              </span>
              <p className="text-[#6B8B78] leading-relaxed text-xs">
                Teselas de referencia visual ({esri?.product || 'World Imagery, Dark Gray y Light Gray Base'}). La vista base Satélite es estática de ubicación y no varía al cambiar el año histórico. Atribución: {esri?.citation || 'Esri, Maxar, Earthstar Geographics, HERE, Garmin, © OpenStreetMap contributors'}.
              </p>
            </div>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="p-4 sm:p-5 border-t border-[#6B8B78]/20 bg-[#EAE4D3] flex items-center justify-between">
          <span className="text-xs text-[#6B8B78]">PROBOSQUE · Protectora de Bosques del Estado de México</span>
          <button
            onClick={onClose}
            className="px-5 py-2 rounded-full bg-[#355044] hover:bg-[#1B2A24] text-white text-xs font-semibold shadow-sm transition-all"
          >
            Entendido
          </button>
        </div>
      </div>
    </div>
  );
};
