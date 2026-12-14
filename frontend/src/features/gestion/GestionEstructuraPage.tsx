import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { InstitucionalHeader } from '../../components/layout/InstitucionalHeader';

type ServicioSalud = {
  clave: string;
  requisito: string;
  nombre: string;
  estado: string;
  bus?: string;
  detalle?: string;
};

type SaludTramite = {
  orquestador: string;
  fecha_operacion: { valor: string; origen: string };
  servicios: ServicioSalud[];
};

const ESTRUCTURA: ServicioSalud[] = [
  { clave: 'orquestador', requisito: '', nombre: 'Orquestador del trámite', estado: 'no_disponible' },
  { clave: 'convocatorias', requisito: 'REQ-01', nombre: 'Publicación y consulta de convocatorias', estado: 'no_disponible' },
  { clave: 'expediente-digital', requisito: 'REQ-02', nombre: 'Postulación, registro de solicitud y expediente digital', estado: 'no_disponible' },
  { clave: 'dictaminacion', requisito: 'REQ-03', nombre: 'Evaluación integral, dictaminación y asignación colegiada', estado: 'no_disponible' },
  { clave: 'formalizacion-seguimiento', requisito: 'REQ-04', nombre: 'Formalización contractual, asignación de insumos, dispersión financiera y seguimiento', estado: 'no_disponible' },
  { clave: 'metricas-cierre', requisito: 'REQ-05', nombre: 'Métricas de desempeño y cierre del programa', estado: 'no_disponible' },
  { clave: 'visor-calculadora', requisito: '', nombre: 'Calculadora de masa forestal y visor', estado: 'no_disponible' },
];

function etiquetaEstado(estado: string) {
  if (estado === 'disponible') return 'Disponible';
  if (estado === 'no_disponible') return 'No disponible';
  return estado;
}

export function GestionEstructuraPage() {
  const [salud, setSalud] = useState<SaludTramite | null>(null);
  const [errorOrquestador, setErrorOrquestador] = useState<string | null>(null);
  const [cargando, setCargando] = useState(true);
  const [busTexto, setBusTexto] = useState<string | null>(null);
  const [probandoBus, setProbandoBus] = useState(false);

  const consultar = useCallback(async () => {
    setCargando(true);
    setErrorOrquestador(null);
    try {
      const respuesta = await fetch('/api/tramite/v1/salud');
      if (!respuesta.ok) {
        setSalud(null);
        setErrorOrquestador(`El orquestador respondió ${respuesta.status}.`);
        return;
      }
      const cuerpo = (await respuesta.json()) as SaludTramite;
      if (!cuerpo || !Array.isArray(cuerpo.servicios)) {
        setSalud(null);
        setErrorOrquestador('El orquestador no entregó el estado de los servicios.');
        return;
      }
      setSalud(cuerpo);
    } catch {
      setSalud(null);
      setErrorOrquestador('El orquestador no respondió. Los servicios de abajo no se marcaron como disponibles.');
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    void consultar();
  }, [consultar]);

  async function probarBus() {
    setProbandoBus(true);
    setBusTexto(null);
    try {
      const respuesta = await fetch('/api/tramite/v1/bus/prueba', { method: 'POST' });
      const cuerpo = await respuesta.json();
      setBusTexto(JSON.stringify(cuerpo, null, 2));
    } catch {
      setBusTexto('El bus no se pudo probar porque el orquestador no respondió.');
    } finally {
      setProbandoBus(false);
    }
  }

  const filas: ServicioSalud[] = salud
    ? [{ clave: 'orquestador', requisito: '', nombre: 'Orquestador del trámite', estado: salud.orquestador }, ...salud.servicios]
    : ESTRUCTURA;

  const fecha = salud?.fecha_operacion;

  return (
    <div className="min-h-screen bg-[#F4F8F9] text-[#111827] font-sans">
      <InstitucionalHeader
        chipTitle="Estado del Sistema"
        chipSubtitle="Servicios del trámite"
        actions={
          <>
            <Link to="/" className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#111827] text-sm font-bold hover:bg-[#F4F8F9]">
              Inicio
            </Link>
            <Link to="/visor" className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#D3D9E1] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0]">
              Visor Forestal
            </Link>
            <Link to="/tramite" className="inline-flex items-center h-[40px] px-4 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E]">
              Trámite
            </Link>
          </>
        }
      />

      <main className="max-w-[1160px] mx-auto px-4 sm:px-8 py-8 space-y-6">
        <section className="space-y-2">
          <p className="text-sm font-bold text-[#0F6938]">Fase 0. Estructura del trámite</p>
          <h1 className="text-[30px] font-bold tracking-[-0.03em] text-[#111827]">
            Servicios del trámite y de la calculadora
          </h1>
          <p className="max-w-3xl text-base leading-relaxed text-[#475569]">
            Esta pantalla solo dice si cada proceso responde. No hay convocatorias, solicitudes, dictámenes ni polígonos.
            Si un servicio está apagado, queda como no disponible.
          </p>
        </section>

        <section className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] p-5 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold text-[#475569]">Fecha de operación</p>
            <p className="text-2xl font-extrabold text-[#0F6938]">{fecha ? fecha.valor : 'Sin dato'}</p>
            <p className="text-sm text-[#475569] mt-0.5">
              {fecha
                ? fecha.origen === 'configuracion'
                  ? 'Sale de la configuración del orquestador.'
                  : 'El orquestador no tiene fecha configurada y usó el reloj del servidor.'
                : 'No hay fecha porque el orquestador no respondió.'}
            </p>
          </div>
          <div className="flex gap-2.5 flex-wrap">
            <button
              type="button"
              onClick={() => void consultar()}
              className="h-[42px] px-5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-[#0F6938] text-white text-sm font-bold hover:bg-[#0B572E] cursor-pointer"
            >
              {cargando ? 'Consultando...' : 'Volver a consultar'}
            </button>
            <button
              type="button"
              onClick={() => void probarBus()}
              disabled={probandoBus}
              className="h-[42px] px-5 rounded-[9px] border-[1.5px] border-[#0F6938] bg-white text-[#135f35] text-sm font-bold hover:bg-[#f0f8f0] disabled:opacity-45 cursor-pointer"
            >
              {probandoBus ? 'Probando el bus...' : 'Probar el bus'}
            </button>
          </div>
        </section>

        {errorOrquestador ? (
          <p className="rounded-[12px] border border-[#DC2626]/30 bg-[#FDE8E8] px-5 py-3.5 text-sm font-semibold text-[#DC2626]">
            {errorOrquestador}
          </p>
        ) : null}

        <div className="bg-[#FCFCFE] border border-[#D3D9E1] rounded-[12px] shadow-[0_4px_12px_rgba(15,23,42,0.08)] overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm border-collapse">
            <thead>
              <tr className="text-[13px] font-bold text-[#475569] bg-[#F4F8F9]/60">
                <th className="py-3 px-4">Requisito</th>
                <th className="py-3 px-4">Servicio</th>
                <th className="py-3 px-4">Nombre</th>
                <th className="py-3 px-4">Estado</th>
                <th className="py-3 px-4">Bus</th>
              </tr>
            </thead>
            <tbody>
              {filas.map((fila) => (
                <tr key={fila.clave} className="border-t border-[#D3D9E1] align-top">
                  <td className="py-3.5 px-4 text-[#475569]">{fila.requisito || '—'}</td>
                  <td className="py-3.5 px-4 font-bold text-[#111827]">{fila.clave}</td>
                  <td className="py-3.5 px-4 max-w-md text-[#111827]">{fila.nombre}</td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold whitespace-nowrap ${
                        fila.estado === 'disponible' ? 'bg-[#E6F2E4] text-[#0F6938]' : 'bg-[#FDE8E8] text-[#DC2626]'
                      }`}
                    >
                      {etiquetaEstado(fila.estado)}
                    </span>
                    {fila.detalle ? <span className="block text-xs text-[#475569] mt-1">{fila.detalle}</span> : null}
                  </td>
                  <td className="py-3.5 px-4 text-[#475569]">{fila.bus ? etiquetaEstado(fila.bus) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {busTexto ? (
          <section className="space-y-2">
            <h2 className="text-xl font-bold text-[#111827]">Resultado de la prueba del bus</h2>
            <pre className="overflow-x-auto whitespace-pre-wrap rounded-[12px] border border-[#D3D9E1] bg-[#111827] p-5 text-xs leading-relaxed text-[#F4F8F9]">
              {busTexto}
            </pre>
          </section>
        ) : null}
      </main>
    </div>
  );
}
