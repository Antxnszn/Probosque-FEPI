import { Link, Outlet } from 'react-router-dom';
import { irAConvocatoriasPublicas, leerCuenta } from './cliente';
import { InstitucionalHeader } from '../../components/layout/InstitucionalHeader';

export function TramiteShell() {
  const cuenta = leerCuenta();

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] font-sans">
      <InstitucionalHeader
        chipTitle={cuenta ? cuenta.nombre : 'Trámite de apoyos 2026'}
        chipSubtitle={cuenta ? cuenta.correo : undefined}
        actions={
          <>
            <Link
              to="/tramite"
              className="inline-flex items-center h-[38px] px-3.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0]"
            >
              Trámite de apoyos
            </Link>
            {cuenta ? (
              <Link
                to="/tramite/avisos"
                className="inline-flex items-center h-[38px] px-3.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#111827] text-sm font-bold hover:bg-[#F4F8F9]"
              >
                Avisos
              </Link>
            ) : null}
            <Link
              to="/gestion"
              className="inline-flex items-center h-[38px] px-3.5 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#475569] text-sm font-bold hover:bg-[#F4F8F9]"
            >
              Estado del sistema
            </Link>
            {cuenta ? (
              <button
                type="button"
                className="inline-flex items-center h-[38px] px-3.5 rounded-[9px] border-[1.5px] border-[#DC2626]/40 bg-white text-[#DC2626] text-sm font-bold hover:bg-[#FDE8E8]"
                onClick={() => irAConvocatoriasPublicas()}
              >
                Salir
              </button>
            ) : (
              <Link
                to="/tramite/entrar"
                className="inline-flex items-center h-[38px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E]"
              >
                Entrar
              </Link>
            )}
          </>
        }
      />
      <main className="max-w-5xl mx-auto px-4 sm:px-8 pt-8 pb-20">
        <Outlet />
      </main>
    </div>
  );
}
