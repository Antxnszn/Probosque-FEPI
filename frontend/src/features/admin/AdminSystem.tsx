import { Server, CheckCircle2, RefreshCw, Satellite } from 'lucide-react';

export function AdminSystem() {
  const services = [
    { name: 'FastAPI REST Core API', status: 'Operativo', latency: '24ms', version: 'v2.1.0' },
    { name: 'PostgreSQL + PostGIS 16', status: 'Operativo', latency: '4ms', version: '16.2-PostGIS' },
    { name: 'Redis Cache & Cola Asíncrona', status: 'Operativo', latency: '1ms', version: '7.2-alpine' },
    { name: 'MinIO Almacén Criptográfico', status: 'Operativo', latency: '12ms', version: 'S3-Compatible' },
    { name: 'Conector Google Earth Engine', status: 'Operativo', latency: '115ms', version: 'API v1' },
  ];

  return (
    <div className="space-y-8 font-sans text-[#111827]">
      {/* Header */}
      <div className="border-b border-[#475569]/20 pb-4">
        <div className="w-8 h-1 rounded-full bg-[#0F6938] mb-2" />
        <h1 className="font-sans text-3xl font-light text-[#111827] flex items-center gap-2.5">
          <Server className="w-6 h-6 text-[#0F6938]" />
          <span>Infraestructura y Servicios Centrales</span>
        </h1>
        <p className="text-sm text-[#475569] mt-1">
          Monitoreo de microservicios, persistencia PostGIS, almacenamiento de evidencias y motor satelital
        </p>
      </div>

      {/* Services Health Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        {services.map((srv) => (
          <div key={srv.name} className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-5 shadow-sm space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-sm text-[#111827] truncate">{srv.name}</span>
              <span className="px-3 py-1 rounded-full bg-[#E6F2E4] text-[#111827] font-semibold text-[11px] flex items-center gap-1 shadow-sm">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#0F6938]" />
                <span>{srv.status}</span>
              </span>
            </div>
            <div className="flex justify-between text-xs text-[#475569] pt-2 border-t border-[#475569]/15">
              <span>Latencia: {srv.latency}</span>
              <span className="font-medium text-[#111827]">{srv.version}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Operational Backlog & Satellite Processing Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* Sync Backlog Card */}
        <div className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-6 shadow-sm space-y-5 text-xs">
          <div className="flex items-center justify-between border-b border-[#475569]/15 pb-3">
            <h3 className="font-sans text-base font-medium text-[#111827] flex items-center gap-2">
              <RefreshCw className="w-4 h-4 text-[#0F6938]" />
              <span>Cola de Sincronización y Transmisión</span>
            </h3>
            <span className="text-xs text-[#475569]">Broker Redis</span>
          </div>

          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="rounded-[12px] bg-[#F4F8F9] p-4 shadow-inner">
              <span className="text-xs text-[#475569] block">En Tránsito</span>
              <span className="font-sans text-2xl sm:text-3xl font-light text-[#111827] tabular-nums mt-1 block">
                17
              </span>
              <span className="text-[11px] text-[#475569] block mt-0.5">En cola de subida</span>
            </div>

            <div className="rounded-[12px] bg-[#F4F8F9] p-4 shadow-inner">
              <span className="text-xs text-[#DC2626] block">Reintentos</span>
              <span className="font-sans text-2xl sm:text-3xl font-light text-[#DC2626] tabular-nums mt-1 block">
                2
              </span>
              <span className="text-[11px] text-[#475569] block mt-0.5">Reintentos activos</span>
            </div>

            <div className="rounded-[12px] bg-[#F4F8F9] p-4 shadow-inner">
              <span className="text-xs text-[#0F6938] block">Almacén S3</span>
              <span className="font-sans text-2xl sm:text-3xl font-light text-[#0F6938] tabular-nums mt-1 block">
                64%
              </span>
              <span className="text-[11px] text-[#475569] block mt-0.5">2.4 TB utilizados</span>
            </div>
          </div>
        </div>

        {/* Satellite Processing Stats */}
        <div className="rounded-[12px] bg-[#FCFCFE] border border-[#475569]/15 p-6 shadow-sm space-y-5 text-xs">
          <div className="flex items-center justify-between border-b border-[#475569]/15 pb-3">
            <h3 className="font-sans text-base font-medium text-[#111827] flex items-center gap-2">
              <Satellite className="w-4 h-4 text-[#0F6938]" />
              <span>Procesamiento Satelital Sentinel-2</span>
            </h3>
            <span className="text-xs text-[#475569]">Pipeline GEE</span>
          </div>

          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="rounded-[12px] bg-[#F4F8F9] p-4 shadow-inner">
              <span className="text-xs text-[#0F6938] block">Completadas</span>
              <span className="font-sans text-2xl sm:text-3xl font-light text-[#0F6938] tabular-nums mt-1 block">
                1,821
              </span>
              <span className="text-[11px] text-[#475569] block mt-0.5">Escenas analizadas</span>
            </div>

            <div className="rounded-[12px] bg-[#F4F8F9] p-4 shadow-inner">
              <span className="text-xs text-[#475569] block">En Proceso</span>
              <span className="font-sans text-2xl sm:text-3xl font-light text-[#111827] tabular-nums mt-1 block">
                14
              </span>
              <span className="text-[11px] text-[#475569] block mt-0.5">En pase orbital</span>
            </div>

            <div className="rounded-[12px] bg-[#F4F8F9] p-4 shadow-inner">
              <span className="text-xs text-[#475569] block">Sin Nubes</span>
              <span className="font-sans text-2xl sm:text-3xl font-light text-[#0F6938] tabular-nums mt-1 block">
                98.2%
              </span>
              <span className="text-[11px] text-[#475569] block mt-0.5">Válidas para triage</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
