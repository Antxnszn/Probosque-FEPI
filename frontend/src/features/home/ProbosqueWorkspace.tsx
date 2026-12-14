import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Compass,
  ArrowRight,
  FileText,
  FolderOpen,
  Smartphone,
  LayoutDashboard,
  Search,
  BarChart3,
  Flame,
  Users,
  Activity,
} from 'lucide-react';
import { db } from '../../db/dexie';
import type { PlotRecord } from '../../types';
import { InstitucionalHeader } from '../../components/layout/InstitucionalHeader';

function etiquetaTriage(status: PlotRecord['triageStatus']) {
  if (status === 'ANOMALY') return { label: 'Requiere revisión', tone: 'bg-[#FDE8E8] text-[#DC2626]' };
  if (status === 'NORMAL') return { label: 'Sin alertas', tone: 'bg-[#E6F2E4] text-[#0F6938]' };
  return { label: 'Pendiente', tone: 'bg-[#eef1f4] text-[#5c6778]' };
}

function etiquetaAuditoria(status: PlotRecord['auditStatus']) {
  if (status === 'COMPLETADA') return 'Auditoría completa';
  if (status === 'EN_CURSO') return 'En revisión de campo';
  if (status === 'CON_INCIDENCIA') return 'Con incidencia';
  return 'Por revisar';
}

export const ProbosqueWorkspace: React.FC = () => {
  const navigate = useNavigate();
  const [scope, setScope] = useState<'all' | 'alerts' | 'approved'>('all');
  const [query, setQuery] = useState('');
  const [plots, setPlots] = useState<PlotRecord[]>([]);

  useEffect(() => {
    let active = true;
    db.plots
      .toArray()
      .then((data) => {
        if (active) setPlots(data);
      })
      .catch(() => {
        if (active) setPlots([]);
      });
    return () => {
      active = false;
    };
  }, []);

  const filteredPlots = plots.filter((p) => {
    if (scope === 'alerts' && p.triageStatus !== 'ANOMALY') return false;
    if (scope === 'approved' && p.subsidyStatus !== 'APROBADO') return false;
    if (!query.trim()) return true;
    const q = query.trim().toLowerCase();
    return (
      p.cadastralKey?.toLowerCase().includes(q) ||
      p.beneficiaryName?.toLowerCase().includes(q) ||
      p.municipality?.toLowerCase().includes(q)
    );
  });

  const secondarySpaces = [
    {
      title: 'Expedientes de parcelas',
      description: 'Predios registrados, superficie y dictámenes.',
      to: '/admin/plots',
      icon: FolderOpen,
    },
    {
      title: 'Panel directivo',
      description: 'Supervisión territorial, mapa operativo y triaje.',
      to: '/admin',
      icon: LayoutDashboard,
    },
    {
      title: 'Técnico de campo',
      description: 'Levantamiento en sitio y muestreo sin conexión.',
      to: '/app',
      icon: Smartphone,
    },
    {
      title: 'Cambiar perfil',
      description: 'Alternar entre técnico de campo y supervisión.',
      to: '/login',
      icon: Users,
    },
    {
      title: 'Estado de servicios',
      description: 'Disponibilidad del orquestador y módulos del trámite.',
      to: '/gestion',
      icon: Activity,
    },
  ];

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] font-sans antialiased">
      <InstitucionalHeader
        chipTitle="Portal de Apoyos y Monitoreo"
        chipSubtitle="Inicio y orientación ciudadana"
        actions={
          <>
            <Link
              to="/visor"
              className="inline-flex items-center gap-1.5 h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0] transition-colors"
            >
              <Compass className="w-4 h-4" />
              <span>Visor Forestal</span>
            </Link>
            <Link
              to="/tramite/convocatorias"
              className="hidden sm:inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#111827] text-sm font-bold hover:bg-[#F4F8F9] transition-colors"
            >
              Convocatorias
            </Link>
            <Link
              to="/tramite"
              className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] transition-colors"
            >
              Entrar al trámite
            </Link>
          </>
        }
      />

      <main className="max-w-[1160px] mx-auto px-4 sm:px-8 py-8 sm:py-10 space-y-10">
        {/* Cabecera de bienvenida clara */}
        <section className="space-y-2 max-w-3xl">
          <span className="inline-flex items-center rounded-full bg-[#E6F2E4] px-3 py-1 text-xs font-bold text-[#0F6938]">
            Protectora de Bosques del Estado de México
          </span>
          <h1 className="text-[28px] sm:text-[34px] font-bold tracking-[-0.03em] text-[#111827] leading-tight">
            ¿Qué deseas consultar o tramitar hoy?
          </h1>
          <p className="text-base text-[#475569] leading-relaxed">
            Elige una opción para abrir el mapa forestal, consultar convocatorias y tramitar un apoyo, o acceder a los expedientes y áreas operativas.
          </p>
        </section>

        {/* Opciones principales (Ciudadanía y Solicitantes) */}
        <section aria-label="Opciones principales" className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* Visor Forestal */}
          <article className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-6 flex flex-col justify-between gap-6">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E6F2E4] px-3 py-1 text-xs font-bold text-[#0F6938]">
                  <Compass className="w-3.5 h-3.5" />
                  <span>Acceso público · Sin cuenta</span>
                </span>
                <span className="text-xs font-semibold text-[#475569]">125 municipios · 2010–2025</span>
              </div>
              <h2 className="text-xl font-bold tracking-[-0.02em] text-[#111827]">
                Visor Forestal Multitemporal
              </h2>
              <p className="text-sm sm:text-[15px] text-[#475569] leading-relaxed">
                Explora la cobertura forestal en el Estado de México, ubica zonas con pérdida arbórea y consulta el monitoreo histórico y actual de incendios.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t border-[#D3D9E1]">
              <button
                type="button"
                onClick={() => navigate('/visor')}
                className="inline-flex items-center gap-2 h-[44px] px-5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] transition-colors cursor-pointer"
              >
                <span>Abrir Visor Forestal</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <Link
                to="/visor/histogramas"
                className="inline-flex items-center gap-1.5 h-[44px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0] hover:border-[#0F6938] transition-colors"
              >
                <BarChart3 className="w-4 h-4" />
                <span>Histogramas</span>
              </Link>
              <Link
                to="/visor/incendios"
                className="inline-flex items-center gap-1.5 h-[44px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#9a3412] text-sm font-bold hover:bg-[#FEF3C7]/40 hover:border-[#9a3412] transition-colors"
              >
                <Flame className="w-4 h-4" />
                <span>Incendios</span>
              </Link>
            </div>
          </article>

          {/* Trámite de Apoyos */}
          <article className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-6 flex flex-col justify-between gap-6">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#edf0f3] px-3 py-1 text-xs font-bold text-[#475569]">
                  <FileText className="w-3.5 h-3.5 text-[#0F6938]" />
                  <span>Solicitantes y personal del trámite</span>
                </span>
                <span className="text-xs font-semibold text-[#475569]">Convocatorias 2026</span>
              </div>
              <h2 className="text-xl font-bold tracking-[-0.02em] text-[#111827]">
                Trámite de Apoyos y Solicitudes
              </h2>
              <p className="text-sm sm:text-[15px] text-[#475569] leading-relaxed">
                Consulta las convocatorias publicadas, inicia una solicitud para tu predio, da seguimiento a tu expediente o ingresa como personal de PROBOSQUE.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t border-[#D3D9E1]">
              <button
                type="button"
                onClick={() => navigate('/tramite')}
                className="inline-flex items-center gap-2 h-[44px] px-5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] transition-colors cursor-pointer"
              >
                <span>Ir a mi trámite</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <Link
                to="/tramite/convocatorias"
                className="inline-flex items-center gap-1.5 h-[44px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0] transition-colors"
              >
                <span>Ver convocatorias</span>
              </Link>
            </div>
          </article>
        </section>

        {/* Otras áreas operativas */}
        <section aria-label="Otras áreas y herramientas" className="space-y-4">
          <div>
            <h2 className="text-xl font-bold tracking-[-0.02em] text-[#111827]">
              Otras áreas y opciones del sistema
            </h2>
            <p className="text-sm text-[#475569] mt-0.5">
              Accesos directos para expedientes técnicos, brigadas en campo y administración.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {secondarySpaces.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className="group bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.06)] p-4 flex flex-col justify-between gap-3 hover:border-[#0F6938] transition-colors"
                >
                  <div className="space-y-2">
                    <div className="w-9 h-9 rounded-[9px] bg-[#E6F2E4] text-[#0F6938] flex items-center justify-center">
                      <Icon className="w-4 h-4" />
                    </div>
                    <h3 className="text-[15px] font-bold text-[#111827] group-hover:text-[#0F6938] transition-colors">
                      {item.title}
                    </h3>
                    <p className="text-xs text-[#475569] leading-relaxed">
                      {item.description}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-[#0F6938]">
                    <span>Abrir</span>
                    <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                  </span>
                </Link>
              );
            })}
          </div>
        </section>

        {/* Acceso rápido a expedientes */}
        <section aria-label="Acceso rápido a expedientes" className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold tracking-[-0.02em] text-[#111827]">
                Acceso rápido a expedientes
              </h2>
              <p className="text-sm text-[#475569] mt-0.5">
                Busca un predio por municipio, titular o clave catastral para abrir su expediente.
              </p>
            </div>
            <Link
              to="/admin/plots"
              className="inline-flex items-center gap-1.5 text-sm font-bold text-[#0F6938] hover:underline"
            >
              <span>Ver todos los expedientes ({plots.length})</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>

          <div className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] overflow-hidden">
            <div className="p-4 border-b border-[#D3D9E1] flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-[#F4F8F9]/60">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-[#475569] absolute left-3.5 top-3 pointer-events-none" />
                <label htmlFor="probosque-quick-search" className="sr-only">
                  Buscar expediente por nombre, municipio o clave catastral
                </label>
                <input
                  id="probosque-quick-search"
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Buscar por municipio, titular o clave catastral..."
                  className="w-full rounded-[9px] border-[1.5px] border-[#aeb8c6] bg-[#fafbfe] pl-10 pr-4 py-2 text-sm text-[#111827] placeholder-[#475569]/70 focus:outline-none focus:border-[#0F6938]"
                />
              </div>

              <div className="flex items-center gap-2 flex-wrap">
                {[
                  { id: 'all', label: 'Todos' },
                  { id: 'alerts', label: 'Con alertas' },
                  { id: 'approved', label: 'Aprobados' },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setScope(tab.id as 'all' | 'alerts' | 'approved')}
                    className={`h-[36px] px-3.5 rounded-[9px] text-xs font-bold border transition-colors cursor-pointer ${
                      scope === tab.id
                        ? 'bg-[#0F6938] text-white border-[#0F6938]'
                        : 'bg-white text-[#475569] border-[#D3D9E1] hover:bg-[#f0f8f0] hover:text-[#135f35]'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            {filteredPlots.length === 0 ? (
              <p className="p-6 text-sm text-[#475569]">
                {plots.length === 0
                  ? 'Todavía no hay expedientes locales registrados en este navegador.'
                  : 'No se encontraron expedientes con ese criterio de búsqueda.'}
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="text-[13px] text-[#475569] font-bold bg-[#F4F8F9]/40">
                      <th className="px-4 py-3">Titular / Predio</th>
                      <th className="px-4 py-3">Municipio</th>
                      <th className="px-4 py-3">Clave catastral</th>
                      <th className="px-4 py-3">Superficie</th>
                      <th className="px-4 py-3">Estado</th>
                      <th className="px-4 py-3"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredPlots.slice(0, 5).map((plot) => {
                      const triage = etiquetaTriage(plot.triageStatus);
                      return (
                        <tr key={plot.id} className="border-t border-[#D3D9E1] hover:bg-[#F4F8F9]/60 transition-colors">
                          <td className="px-4 py-3.5">
                            <div className="font-bold text-[#111827]">{plot.beneficiaryName}</div>
                            <div className="text-xs text-[#475569]">{etiquetaAuditoria(plot.auditStatus)}</div>
                          </td>
                          <td className="px-4 py-3.5 text-[#111827]">{plot.municipality}</td>
                          <td className="px-4 py-3.5 font-mono text-xs text-[#475569]">{plot.cadastralKey}</td>
                          <td className="px-4 py-3.5 tabular-nums text-[#111827]">{plot.areaHa.toFixed(1)} ha</td>
                          <td className="px-4 py-3.5">
                            <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-bold ${triage.tone}`}>
                              {triage.label}
                            </span>
                          </td>
                          <td className="px-4 py-3.5 text-right">
                            <button
                              type="button"
                              onClick={() => navigate(`/admin/plots/${plot.id}`)}
                              className="h-[36px] px-3.5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-white text-[#135f35] text-xs font-bold hover:bg-[#f0f8f0] transition-colors cursor-pointer"
                            >
                              Ver expediente
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
};
