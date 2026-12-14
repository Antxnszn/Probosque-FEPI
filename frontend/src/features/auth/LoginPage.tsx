import { useNavigate, Link } from 'react-router-dom';
import { Smartphone, Monitor, ArrowRight, ShieldCheck, Compass } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { InstitucionalHeader } from '../../components/layout/InstitucionalHeader';

export function LoginPage() {
  const navigate = useNavigate();
  const { switchRole } = useAuth();

  const handleSelectRole = (role: 'TECHNICIAN' | 'ADMIN') => {
    switchRole(role);
    if (role === 'TECHNICIAN') {
      navigate('/app');
    } else {
      navigate('/admin');
    }
  };

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] flex flex-col font-sans">
      <InstitucionalHeader
        chipTitle="Acceso Operativo"
        chipSubtitle="Selección de perfil"
        actions={
          <>
            <Link
              to="/"
              className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#111827] text-sm font-bold hover:bg-[#F4F8F9]"
            >
              Inicio
            </Link>
            <Link
              to="/tramite"
              className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E]"
            >
              Trámite de apoyos
            </Link>
          </>
        }
      />

      <main className="flex-1 flex items-center justify-center p-4 sm:p-8">
        <div className="w-full max-w-4xl space-y-6">
          <div className="space-y-1.5">
            <h1 className="text-[28px] sm:text-[32px] font-bold tracking-[-0.03em] text-[#111827]">
              Elige tu perfil operativo
            </h1>
            <p className="text-base text-[#475569]">
              Selecciona el módulo de levantamiento en campo o supervisión territorial.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <button
              type="button"
              onClick={() => handleSelectRole('TECHNICIAN')}
              className="group text-left bg-[#FCFCFE] border border-[#D3D9E1] hover:border-[#0F6938] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-6 flex flex-col justify-between gap-5 transition-colors cursor-pointer"
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="w-11 h-11 rounded-[10px] bg-[#E6F2E4] text-[#0F6938] flex items-center justify-center">
                    <Smartphone className="w-5 h-5" />
                  </div>
                  <span className="text-xs font-bold px-3 py-1 rounded-full bg-[#edf0f3] text-[#475569]">
                    Operación In Situ
                  </span>
                </div>
                <div>
                  <h2 className="text-xl font-bold text-[#111827] group-hover:text-[#0F6938]">
                    Técnico de Campo
                  </h2>
                  <p className="text-sm text-[#475569] mt-1 leading-relaxed">
                    Levantamiento in situ, geocerca, muestreo de unidades circulares, captura fotográfica y resguardo local Dexie.
                  </p>
                </div>
                <div className="text-xs text-[#475569] pt-2 border-t border-[#D3D9E1]">
                  <strong className="text-[#111827]">Ing. Juan Pérez</strong> · Brigada de campo regional
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-[#D3D9E1] text-sm font-bold text-[#0F6938]">
                <span>Ingresar a modo técnico</span>
                <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
              </div>
            </button>

            <button
              type="button"
              onClick={() => handleSelectRole('ADMIN')}
              className="group text-left bg-[#FCFCFE] border border-[#D3D9E1] hover:border-[#0F6938] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-6 flex flex-col justify-between gap-5 transition-colors cursor-pointer"
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="w-11 h-11 rounded-[10px] bg-[#0F6938] text-white flex items-center justify-center">
                    <Monitor className="w-5 h-5" />
                  </div>
                  <span className="text-xs font-bold px-3 py-1 rounded-full bg-[#edf0f3] text-[#475569]">
                    Sede Central
                  </span>
                </div>
                <div>
                  <h2 className="text-xl font-bold text-[#111827] group-hover:text-[#0F6938]">
                    Supervisión y Dictamen
                  </h2>
                  <p className="text-sm text-[#475569] mt-1 leading-relaxed">
                    Supervisión del acervo, mapa geoespacial, inspección multitemporal Sentinel-2 y evaluación de subsidios.
                  </p>
                </div>
                <div className="text-xs text-[#475569] pt-2 border-t border-[#D3D9E1]">
                  <strong className="text-[#111827]">Dra. Elena Ramos</strong> · Supervisora de Auditoría y Fomento
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-[#D3D9E1] text-sm font-bold text-[#0F6938]">
                <span>Ingresar a sede central</span>
                <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
              </div>
            </button>
          </div>

          <div className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.06)] p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-[10px] bg-[#E6F2E4] text-[#0F6938] flex items-center justify-center">
                <Compass className="w-5 h-5" />
              </div>
              <div>
                <p className="text-sm font-bold text-[#111827]">Consulta Ciudadana Abierta</p>
                <p className="text-xs text-[#475569]">Accede directamente al Visor Forestal Multitemporal sin credenciales</p>
              </div>
            </div>
            <Link
              to="/visor"
              className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] transition-colors"
            >
              Abrir Visor Forestal
            </Link>
          </div>

          <div className="bg-[#f3f8f2] border border-[#c5ddc4] rounded-[10px] p-4 text-xs text-[#475569] text-center space-y-1">
            <p className="font-bold text-[#0F6938] flex items-center justify-center gap-1.5">
              <ShieldCheck className="w-4 h-4" />
              Principio Institucional PROBOSQUE
            </p>
            <p>
              El técnico captura la realidad in situ. El backend procesa y preserva. El equipo directivo interpreta y dictamina.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
