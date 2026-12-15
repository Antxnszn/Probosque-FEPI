import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Compass,
  ArrowRight,
  FileText,
  BarChart3,
  Flame,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import { InstitucionalHeader } from '../../components/layout/InstitucionalHeader';

const GUIDE_ITEMS = [
  {
    title: 'Consulta abierta sin cuenta',
    description:
      'Cualquier persona puede explorar el mapa de bosques y leer las convocatorias vigentes de forma libre y gratuita.',
    icon: Compass,
  },
  {
    title: 'Tu trámite en tu propia cuenta',
    description:
      'Si deseas solicitar un apoyo para un predio, crea tu cuenta o inicia sesión para enviar tu solicitud y ver tus avisos.',
    icon: UserCheck,
  },
  {
    title: 'Datos y documentos protegidos',
    description:
      'Los expedientes, documentos personales y registros privados no son visibles desde esta página y requieren acceso autorizado.',
    icon: ShieldCheck,
  },
];

export const ProbosqueWorkspace: React.FC = () => {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] font-sans antialiased flex flex-col">
      <InstitucionalHeader
        chipTitle="Portal Ciudadano"
        chipSubtitle="Bosques y apoyos del Estado de México"
        actions={
          <>
            <Link
              to="/visor"
              className="inline-flex items-center gap-1.5 h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0] transition-colors"
            >
              <Compass className="w-4 h-4" />
              <span>Mapa forestal</span>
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
              Iniciar sesión
            </Link>
          </>
        }
      />

      <main className="flex-1 w-full max-w-[1160px] mx-auto px-4 sm:px-8 py-8 sm:py-12 space-y-10">
        {/* Bienvenida para cualquier persona */}
        <section className="space-y-3 max-w-3xl">
          <span className="inline-flex items-center rounded-full bg-[#E6F2E4] px-3 py-1 text-xs font-bold text-[#0F6938]">
            Protectora de Bosques del Estado de México
          </span>
          <h1 className="text-[28px] sm:text-[36px] font-bold tracking-[-0.03em] text-[#111827] leading-tight">
            ¿Qué deseas consultar o tramitar hoy?
          </h1>
          <p className="text-base text-[#475569] leading-relaxed">
            Conoce el estado de los bosques en tu municipio, consulta las convocatorias de apoyo disponibles o entra con tu cuenta para iniciar y dar seguimiento a tu solicitud.
          </p>
        </section>

        {/* Opciones principales para el público general */}
        <section aria-label="Opciones principales" className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Mapa forestal público */}
          <article className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-6 flex flex-col justify-between gap-6">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E6F2E4] px-3 py-1 text-xs font-bold text-[#0F6938]">
                  <Compass className="w-3.5 h-3.5" />
                  <span>Acceso libre · Sin cuenta</span>
                </span>
                <span className="text-xs font-semibold text-[#475569]">125 municipios · 2010–2025</span>
              </div>
              <h2 className="text-xl font-bold tracking-[-0.02em] text-[#111827]">
                Mapa forestal del Estado de México
              </h2>
              <p className="text-sm sm:text-[15px] text-[#475569] leading-relaxed">
                Explora de forma visual los bosques de cada municipio, revisa cómo ha cambiado la vegetación con el paso de los años y consulta el monitoreo de incendios.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-3 border-t border-[#D3D9E1]">
              <button
                type="button"
                onClick={() => navigate('/visor')}
                className="inline-flex items-center gap-2 h-[44px] px-5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] transition-colors cursor-pointer"
              >
                <span>Explorar mapa</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <Link
                to="/visor/histogramas"
                className="inline-flex items-center gap-1.5 h-[44px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0] hover:border-[#0F6938] transition-colors"
              >
                <BarChart3 className="w-4 h-4" />
                <span>Cambios por año</span>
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

          {/* Apoyos y convocatorias */}
          <article className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-6 flex flex-col justify-between gap-6">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#edf0f3] px-3 py-1 text-xs font-bold text-[#475569]">
                  <FileText className="w-3.5 h-3.5 text-[#0F6938]" />
                  <span>Programas y solicitudes</span>
                </span>
                <span className="text-xs font-semibold text-[#475569]">Convocatorias 2026</span>
              </div>
              <h2 className="text-xl font-bold tracking-[-0.02em] text-[#111827]">
                Apoyos y convocatorias vigentes
              </h2>
              <p className="text-sm sm:text-[15px] text-[#475569] leading-relaxed">
                Consulta las convocatorias publicadas para el cuidado y aprovechamiento sustentable de los bosques, o accede con tu cuenta para iniciar y revisar tu trámite.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-3 border-t border-[#D3D9E1]">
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

        {/* Orientación sencilla sobre privacidad y uso del portal */}
        <section aria-label="Cómo funciona el portal" className="space-y-4">
          <div>
            <h2 className="text-lg font-bold tracking-[-0.02em] text-[#111827]">
              Cómo funciona este portal
            </h2>
            <p className="text-sm text-[#475569] mt-0.5">
              Pensado para que cualquier persona encuentre información útil de manera clara y segura.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {GUIDE_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.05)] p-5 space-y-2.5"
                >
                  <div className="w-9 h-9 rounded-[9px] bg-[#E6F2E4] text-[#0F6938] flex items-center justify-center">
                    <Icon className="w-4 h-4" />
                  </div>
                  <h3 className="text-[15px] font-bold text-[#111827]">{item.title}</h3>
                  <p className="text-sm text-[#475569] leading-relaxed">{item.description}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      <footer className="border-t border-[#D3D9E1] bg-white/80 mt-8">
        <div className="max-w-[1160px] mx-auto px-4 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-2 text-xs text-[#475569]">
          <span className="font-semibold text-[#111827]">
            Protectora de Bosques del Estado de México (PROBOSQUE)
          </span>
          <span>Portal de consulta pública y orientación ciudadana</span>
        </div>
      </footer>
    </div>
  );
};
