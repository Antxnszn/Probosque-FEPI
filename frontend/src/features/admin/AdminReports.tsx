import { useState } from 'react';
import {
  FileSpreadsheet,
  Download,
  Filter,
  CheckCircle2,
} from 'lucide-react';

export function AdminReports() {
  const [municipality, setMunicipality] = useState('ALL');
  const [program, setProgram] = useState('REFORESTACION_2026');
  const [downloading, setDownloading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  function handleExport(selectedFormat: 'CSV' | 'XLSX' | 'PDF' | 'GeoJSON') {
    setDownloading(true);
    setTimeout(() => {
      setDownloading(false);
      setMessage(`Reporte consolidado generado en formato ${selectedFormat}. Descarga iniciada.`);
      setTimeout(() => setMessage(null), 4000);
    }, 1200);
  }

  return (
    <div className="space-y-8 font-sans text-[#111827]">
      {/* Header */}
      <div className="border-b border-[#475569]/20 pb-4">
        <div className="w-8 h-1 rounded-full bg-[#0F6938] mb-2" />
        <h1 className="font-sans text-3xl font-light text-[#111827] flex items-center gap-2.5">
          <FileSpreadsheet className="w-6 h-6 text-[#0F6938]" />
          <span>Informes Oficiales y Exportación</span>
        </h1>
        <p className="text-sm text-[#475569] mt-1">
          Generación institucional de padrones de fomento, actas de auditoría in situ y capas vectoriales
        </p>
      </div>

      {message && (
        <div className="p-4 bg-[#E6F2E4]/50 border border-[#0F6938]/30 rounded-[12px] text-xs text-[#111827] flex items-center gap-2.5 shadow-sm">
          <CheckCircle2 className="w-4 h-4 text-[#0F6938]" />
          <span className="font-medium">{message}</span>
        </div>
      )}

      {/* Recessed Clay Filter Well */}
      <div className="rounded-[12px] bg-[#FCFCFE] p-6 border border-[#D3D9E1] shadow-[0_4px_12px_rgba(15,23,42,0.08)] space-y-4 text-xs">
        <h3 className="font-sans text-base font-medium text-[#111827] flex items-center gap-2">
          <Filter className="w-4 h-4 text-[#0F6938]" />
          <span>Criterios de Agrupamiento y Corte</span>
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-[#475569] font-semibold mb-1.5">Programa de Conservación</label>
            <select
              value={program}
              onChange={(e) => setProgram(e.target.value)}
              className="w-full bg-[#F4F8F9] rounded-full px-4 py-2.5 text-[#111827] focus:outline-none shadow-inner"
            >
              <option value="REFORESTACION_2026">Reforestación y Restauración Integral 2026</option>
              <option value="PAGO_SERVICIOS_2026">Pago por Servicios Ambientales Hidrológicos</option>
              <option value="PLANTACIONES_COMERCIALES">Plantaciones Forestales Sustentables</option>
            </select>
          </div>

          <div>
            <label className="block text-[#475569] font-semibold mb-1.5">Municipio o Región Forestal</label>
            <select
              value={municipality}
              onChange={(e) => setMunicipality(e.target.value)}
              className="w-full bg-[#F4F8F9] rounded-full px-4 py-2.5 text-[#111827] focus:outline-none shadow-inner"
            >
              <option value="ALL">Todo el Estado de México (125 Municipios)</option>
              <option value="Zinacantepec">Zinacantepec</option>
              <option value="Valle de Bravo">Valle de Bravo</option>
              <option value="Amanalco">Amanalco de Becerra</option>
              <option value="Temascaltepec">Temascaltepec</option>
              <option value="Villa del Carbón">Villa del Carbón</option>
              <option value="Ocuilan">Ocuilan</option>
            </select>
          </div>

          <div>
            <label className="block text-[#475569] font-semibold mb-1.5">Ejercicio Presupuestal</label>
            <select className="w-full bg-[#F4F8F9] rounded-full px-4 py-2.5 text-[#111827] focus:outline-none shadow-inner">
              <option>Ejercicio Fiscal 2026 (Corte Vigente)</option>
              <option>Ejercicio Fiscal 2025 (Cierre Anual)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Export Options Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* CSV */}
        <div className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-6 shadow-sm flex flex-col justify-between space-y-5">
          <div className="space-y-2">
            <span className="text-xs font-semibold text-[#0F6938] bg-[#edf0f3] px-3 py-1 rounded-full">
              Formato CSV
            </span>
            <h4 className="font-sans text-lg font-medium text-[#111827] mt-2">
              Padrón de Beneficiarios
            </h4>
            <p className="text-xs text-[#475569] leading-relaxed">
              Matriz tabular con claves catastrales, hectáreas elegibles y montos dictaminados.
            </p>
          </div>
          <button
            onClick={() => handleExport('CSV')}
            disabled={downloading}
            className="w-full py-2.5 bg-[#edf0f3] hover:bg-[#0F6938] hover:text-white text-[#111827] rounded-full text-xs font-semibold transition-all shadow-sm flex items-center justify-center gap-2"
          >
            <Download className="w-4 h-4" />
            <span>Descargar CSV</span>
          </button>
        </div>

        {/* XLSX */}
        <div className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-6 shadow-sm flex flex-col justify-between space-y-5">
          <div className="space-y-2">
            <span className="text-xs font-semibold text-[#0F6938] bg-[#edf0f3] px-3 py-1 rounded-full">
              Formato XLSX
            </span>
            <h4 className="font-sans text-lg font-medium text-[#111827] mt-2">
              Cédula Bioestadística
            </h4>
            <p className="text-xs text-[#475569] leading-relaxed">
              Libro analítico con estimadores de razón Cochran e intervalos de confianza t-Student.
            </p>
          </div>
          <button
            onClick={() => handleExport('XLSX')}
            disabled={downloading}
            className="w-full py-2.5 bg-[#edf0f3] hover:bg-[#0F6938] hover:text-white text-[#111827] rounded-full text-xs font-semibold transition-all shadow-sm flex items-center justify-center gap-2"
          >
            <Download className="w-4 h-4" />
            <span>Descargar XLSX</span>
          </button>
        </div>

        {/* PDF */}
        <div className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-6 shadow-sm flex flex-col justify-between space-y-5">
          <div className="space-y-2">
            <span className="text-xs font-semibold text-[#DC2626] bg-[#FDE8E8] px-3 py-1 rounded-full">
              Formato PDF
            </span>
            <h4 className="font-sans text-lg font-medium text-[#111827] mt-2">
              Dictamen Oficial Certificado
            </h4>
            <p className="text-xs text-[#475569] leading-relaxed">
              Expedientes membretados con sellos institucionales y firmas de dictaminación.
            </p>
          </div>
          <button
            onClick={() => handleExport('PDF')}
            disabled={downloading}
            className="clay-btn-terracotta w-full py-2.5 text-xs text-white shadow-sm flex items-center justify-center gap-2"
          >
            <Download className="w-4 h-4" />
            <span>Generar PDF</span>
          </button>
        </div>

        {/* GeoJSON */}
        <div className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-6 shadow-sm flex flex-col justify-between space-y-5">
          <div className="space-y-2">
            <span className="text-xs font-semibold text-[#0F6938] bg-[#edf0f3] px-3 py-1 rounded-full">
              Formato GeoJSON
            </span>
            <h4 className="font-sans text-lg font-medium text-[#111827] mt-2">
              Capas Vectoriales SIG
            </h4>
            <p className="text-xs text-[#475569] leading-relaxed">
              Polígonos georreferenciados en WGS84 para visualización en QGIS o ArcGIS.
            </p>
          </div>
          <button
            onClick={() => handleExport('GeoJSON')}
            disabled={downloading}
            className="w-full py-2.5 bg-[#edf0f3] hover:bg-[#0F6938] hover:text-white text-[#111827] rounded-full text-xs font-semibold transition-all shadow-sm flex items-center justify-center gap-2"
          >
            <Download className="w-4 h-4" />
            <span>Exportar GeoJSON</span>
          </button>
        </div>
      </div>
    </div>
  );
}
