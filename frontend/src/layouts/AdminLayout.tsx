import { useState } from 'react';
import { NavLink, Outlet, Link } from 'react-router-dom';
import {
  Trees,
  Compass,
  ArrowRightLeft,
  Menu,
  X,
  FileSpreadsheet,
  Users,
  Server,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { InstitucionalHeader } from '../components/layout/InstitucionalHeader';

export function AdminLayout() {
  const { switchRole } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navItems = [
    { to: '/admin', label: 'Resumen', end: true },
    { to: '/admin/map', label: 'Mapa Operativo' },
    { to: '/admin/plots', label: 'Parcelas' },
    { to: '/admin/triage', label: 'Triage Satelital' },
    { to: '/admin/audits', label: 'Auditorías' },
    { to: '/admin/subsidies', label: 'Dictamen' },
    { to: '/admin/evidence', label: 'Evidencias' },
  ];

  const secondaryItems = [
    { to: '/admin/users', label: 'Padrón Técnico', icon: Users },
    { to: '/admin/reports', label: 'Reportes', icon: FileSpreadsheet },
    { to: '/admin/system', label: 'Sistema', icon: Server },
  ];

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] font-sans antialiased">
      <InstitucionalHeader
        chipTitle="Panel Directivo"
        chipSubtitle="Supervisión y Dictamen"
        actions={
          <>
            <Link
              to="/visor"
              className="hidden sm:inline-flex items-center gap-1.5 h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0]"
            >
              <Compass className="w-4 h-4" />
              <span>Visor Forestal</span>
            </Link>
            <button
              type="button"
              onClick={() => switchRole('TECHNICIAN')}
              className="inline-flex items-center gap-1.5 h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] cursor-pointer"
              title="Cambiar a Vista Operativa de Técnico de Campo"
            >
              <ArrowRightLeft className="w-4 h-4" />
              <span className="hidden sm:inline">Modo Técnico</span>
            </button>
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="lg:hidden inline-flex items-center justify-center h-[40px] w-[40px] rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#111827] cursor-pointer"
              aria-label="Menú móvil"
            >
              {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </>
        }
      />

      <div className="flex flex-col lg:flex-row min-h-[calc(100vh-90px)]">
        {/* Institutional Green Sidebar matching Cascaron.tsx */}
        <aside
          className={`${
            mobileMenuOpen ? 'block' : 'hidden'
          } lg:block w-full lg:w-[266px] lg:shrink-0 bg-[linear-gradient(180deg,#123b2b_0%,#143f2d_64%,#21543a_100%)] text-white px-3 py-6`}
        >
          <div className="flex items-center gap-3 px-2.5 pb-6">
            <div className="w-9 h-9 rounded-[10px] bg-white/10 text-[#80c28a] flex items-center justify-center shrink-0">
              <Trees className="w-5 h-5" />
            </div>
            <div>
              <strong className="block text-[15px] leading-tight">Supervisión PROBOSQUE</strong>
              <small className="block text-[11px] opacity-90 mt-0.5">Dictamen y seguimiento</small>
            </div>
          </div>

          <nav aria-label="Navegación panel directivo" className="space-y-1">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-3 rounded-[10px] text-[15px] transition-colors ${
                    isActive
                      ? 'bg-[linear-gradient(90deg,#46794c,#3b704c)] font-semibold text-white'
                      : 'text-white/95 hover:bg-white/12'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}

            <div className="pt-3 mt-3 border-t border-white/15 space-y-1">
              {secondaryItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3.5 py-2.5 rounded-[10px] text-[14px] transition-colors ${
                        isActive
                          ? 'bg-[linear-gradient(90deg,#46794c,#3b704c)] font-semibold text-white'
                          : 'text-white/85 hover:bg-white/12'
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 opacity-80" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>

            <div className="pt-3 mt-3 border-t border-white/15 space-y-1">
              <Link
                to="/"
                onClick={() => setMobileMenuOpen(false)}
                className="flex items-center gap-3 px-3.5 py-2.5 rounded-[10px] text-[14px] text-white/85 hover:bg-white/12"
              >
                Volver al inicio
              </Link>
              <Link
                to="/tramite"
                onClick={() => setMobileMenuOpen(false)}
                className="flex items-center gap-3 px-3.5 py-2.5 rounded-[10px] text-[14px] text-white/85 hover:bg-white/12"
              >
                Ir a Trámite
              </Link>
            </div>
          </nav>
        </aside>

        {/* Main Workspace */}
        <main className="flex-1 min-w-0 p-5 sm:p-8 pb-20">
          <div className="max-w-6xl mx-auto">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
