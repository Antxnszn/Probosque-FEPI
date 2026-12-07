import React, { useMemo, useState } from 'react';
import { ArrowRight, AlertCircle, AlertTriangle, Clock, ArrowLeftRight, RefreshCw } from 'lucide-react';
import type { TransitionStatsResponse, AnnualStatsSeries } from '../types/forest';

interface ForestTransitionMatrixProps {
  transitionStats: TransitionStatsResponse | null;
  annualStatsSeries?: AnnualStatsSeries[];
  yearFrom: number;
  yearTo: number;
  onChangeYears?: (from: number, to: number) => void;
  onRetry?: () => void;
}

const MVP_YEARS = Array.from({ length: 16 }, (_, i) => 2010 + i);

export const ForestTransitionMatrix: React.FC<ForestTransitionMatrixProps> = ({
  transitionStats,
  annualStatsSeries = [],
  yearFrom,
  yearTo,
  onChangeYears,
  onRetry,
}) => {
  const [showPersistence, setShowPersistence] = useState<boolean>(false);

  const isInvalidOrder = yearFrom >= yearTo;

  const filteredTransitions = useMemo(() => {
    if (!transitionStats || transitionStats.data_status !== 'ready') return [];
    return transitionStats.transitions.filter((t) => (showPersistence ? true : !t.is_persistence));
  }, [transitionStats, showPersistence]);

  // Class-level net balance summary derived from ingested annual series when pixel cross-tab is pending
  const classNetBalances = useMemo(() => {
    if (isInvalidOrder || annualStatsSeries.length === 0) return { balances: [], nodataMax: 0 };
    const sFrom = annualStatsSeries.find((s) => s.year === yearFrom);
    const sTo = annualStatsSeries.find((s) => s.year === yearTo);
    if (!sFrom || !sTo) return { balances: [], nodataMax: 0 };

    let nodataMax = Math.max(sFrom.nodata_area_ha ?? 0, sTo.nodata_area_ha ?? 0);
    const merged = new Map<
      number,
      { code: number; name_es: string; hex_color: string; areaFrom: number; areaTo: number }
    >();

    for (const c of sFrom.classes) {
      if (c.code === 27) {
        nodataMax = Math.max(nodataMax, c.area_ha ?? 0);
        continue;
      }
      merged.set(c.code, {
        code: c.code,
        name_es: c.name_es,
        hex_color: c.hex_color,
        areaFrom: c.area_ha ?? 0,
        areaTo: 0,
      });
    }

    for (const c of sTo.classes) {
      if (c.code === 27) {
        nodataMax = Math.max(nodataMax, c.area_ha ?? 0);
        continue;
      }
      const existing = merged.get(c.code);
      if (existing) {
        existing.areaTo = c.area_ha ?? 0;
      } else {
        merged.set(c.code, {
          code: c.code,
          name_es: c.name_es,
          hex_color: c.hex_color,
          areaFrom: 0,
          areaTo: c.area_ha ?? 0,
        });
      }
    }

    const balances = Array.from(merged.values())
      .map((item) => ({ ...item, delta: item.areaTo - item.areaFrom }))
      .filter((b) => b.areaFrom > 0 || b.areaTo > 0)
      .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta));

    return { balances, nodataMax };
  }, [annualStatsSeries, yearFrom, yearTo, isInvalidOrder]);

  const yearSelectors = onChangeYears ? (
    <div className="flex items-center gap-1.5 text-xs">
      <select
        aria-label="Año origen para transiciones"
        value={yearFrom}
        onChange={(e) => onChangeYears(Number(e.target.value), yearTo)}
        className="bg-[#EAE4D3] border border-[#6B8B78]/25 rounded-lg px-2 py-1 text-xs font-semibold text-[#1B2A24]"
      >
        {MVP_YEARS.map((y) => (
          <option key={y} value={y}>
            {y}
          </option>
        ))}
      </select>
      <ArrowRight className="w-3.5 h-3.5 text-[#6B8B78]" />
      <select
        aria-label="Año destino para transiciones"
        value={yearTo}
        onChange={(e) => onChangeYears(yearFrom, Number(e.target.value))}
        className="bg-[#EAE4D3] border border-[#6B8B78]/25 rounded-lg px-2 py-1 text-xs font-semibold text-[#1B2A24]"
      >
        {MVP_YEARS.map((y) => (
          <option key={y} value={y}>
            {y}
          </option>
        ))}
      </select>
    </div>
  ) : null;

  if (isInvalidOrder) {
    return (
      <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/30 p-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-3">
          <AlertCircle className="w-5 h-5 text-[#E0643A] shrink-0" />
          <div>
            <h4 className="font-semibold text-[#1B2A24]">Rango de años inválido para análisis de transiciones</h4>
            <p className="text-[#6B8B78]">
              El año origen ({yearFrom}) debe ser estrictamente anterior al año destino ({yearTo}) para calcular la matriz de cambios.
            </p>
          </div>
        </div>
        {onChangeYears && (
          <button
            type="button"
            onClick={() =>
              onChangeYears(
                yearFrom === yearTo ? 2010 : Math.min(yearFrom, yearTo),
                yearFrom === yearTo ? 2025 : Math.max(yearFrom, yearTo)
              )
            }
            className="px-4 py-2 rounded-full bg-[#355044] text-white font-semibold flex items-center gap-1.5 shrink-0"
          >
            <ArrowLeftRight className="w-3.5 h-3.5" />
            <span>Corregir orden de años</span>
          </button>
        )}
      </div>
    );
  }

  if (transitionStats?.data_status === 'unavailable') {
    return (
      <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/30 p-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 text-[#E0643A] shrink-0" />
          <div>
            <h4 className="font-semibold text-[#1B2A24]">
              Servicio de matriz de transiciones no disponible temporalmente
            </h4>
            <p className="text-[#6B8B78]">
              No fue posible consultar la matriz de cambios ({yearFrom} → {yearTo}) por una falla temporal del servidor o de conexión.
            </p>
          </div>
        </div>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="px-4 py-2 rounded-full bg-[#E0643A] hover:bg-[#c9532b] text-white font-semibold flex items-center gap-1.5 shrink-0"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Reintentar consulta</span>
          </button>
        )}
      </div>
    );
  }

  if (transitionStats?.data_status === 'ready' && transitionStats.transitions.length > 0) {
    const validCommon = transitionStats.valid_common_area_ha ?? 0;
    const excludedNodata = transitionStats.excluded_nodata_ha ?? 0;
    const changedHa = transitionStats.changed_area_ha ?? 0;
    const unchangedHa = transitionStats.unchanged_area_ha ?? 0;

    return (
      <div className="rounded-2xl bg-[#F4F1EA] p-4 space-y-3 shadow-inner animate-fadeIn">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <span className="text-xs font-semibold text-[#1B2A24] block">
              Matriz de Transiciones de Uso del Suelo ({yearFrom} → {yearTo})
            </span>
            <span className="text-[11px] text-[#6B8B78]">
              Área común válida: {validCommon.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha · Excluida sin observación (no-data):{' '}
              <strong className="text-[#355044]">{excludedNodata.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha</strong>
            </span>
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            {yearSelectors}
            <label className="inline-flex items-center gap-2 text-xs text-[#355044] font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={showPersistence}
                onChange={(e) => setShowPersistence(e.target.checked)}
                className="rounded accent-[#355044]"
              />
              <span>Incluir permanencia ({unchangedHa.toLocaleString('es-MX', { maximumFractionDigits: 0 })} ha)</span>
            </label>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2.5 rounded-xl bg-[#EAE4D3] p-2.5 text-xs">
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Superficie con cambio de clase</span>
            <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#E0643A] tabular-nums">
              {changedHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
            </strong>
          </div>
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Superficie permanente</span>
            <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#355044] tabular-nums">
              {unchangedHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
            </strong>
          </div>
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Excluida por no-data (clase 27)</span>
            <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24] tabular-nums">
              {excludedNodata.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
            </strong>
          </div>
        </div>

        <div className="max-h-52 overflow-y-auto rounded-xl border border-[#6B8B78]/15 bg-[#EAE4D3]">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 bg-[#D9D1B8] text-[#1B2A24] text-[11px]">
              <tr>
                <th className="py-1.5 px-3 font-semibold">Clase Origen ({yearFrom})</th>
                <th className="py-1.5 px-2 font-semibold text-center"> Flujo </th>
                <th className="py-1.5 px-3 font-semibold">Clase Destino ({yearTo})</th>
                <th className="py-1.5 px-3 font-semibold text-right">Superficie (ha)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#6B8B78]/15">
              {filteredTransitions.map((cell) => (
                <tr key={`${cell.class_from}-${cell.class_to}`} className="hover:bg-[#D9D1B8]/50">
                  <td className="py-1.5 px-3">
                    <span className="inline-flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: cell.hex_from }} />
                      <span>{cell.name_from}</span>
                    </span>
                  </td>
                  <td className="py-1.5 px-2 text-center text-[#6B8B78]">
                    <ArrowRight className="w-3.5 h-3.5 inline" />
                  </td>
                  <td className="py-1.5 px-3">
                    <span className="inline-flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: cell.hex_to }} />
                      <span>{cell.name_to}</span>
                    </span>
                  </td>
                  <td className="py-1.5 px-3 text-right font-semibold tabular-nums text-[#1B2A24]">
                    {(cell.area_ha ?? 0).toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // Honest pending_ingest state for pixel cross-tabulation + transparent net balance table from annual series
  const hasBalances = classNetBalances.balances.length > 0;

  return (
    <div className="rounded-2xl bg-[#F4F1EA] p-4 space-y-3 shadow-inner animate-fadeIn">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2.5 rounded-xl bg-[#EAE4D3] p-3 text-xs">
        <div className="flex items-start gap-2.5">
          <Clock className="w-4 h-4 text-[#E0643A] shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-[#1B2A24] block">
              Matriz píxel a píxel ({yearFrom} → {yearTo}) pendiente de ingesta cruzada
            </span>
            <span className="text-[#6B8B78]">
              La tabulación cruzada píxel a píxel aún no está disponible para este par de años. Se muestra el balance neto verificado por clase oficial excluyendo áreas sin observación (clase 27:{' '}
              <strong className="text-[#355044]">
                {classNetBalances.nodataMax.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
              </strong>
              ).
            </span>
          </div>
        </div>
        {yearSelectors}
      </div>

      {hasBalances && (
        <div className="max-h-48 overflow-y-auto rounded-xl border border-[#6B8B78]/15 bg-[#EAE4D3]">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 bg-[#D9D1B8] text-[#1B2A24] text-[11px]">
              <tr>
                <th className="py-1.5 px-3 font-semibold">Categoría Oficial</th>
                <th className="py-1.5 px-3 font-semibold text-right">{yearFrom} (ha)</th>
                <th className="py-1.5 px-3 font-semibold text-right">{yearTo} (ha)</th>
                <th className="py-1.5 px-3 font-semibold text-right">Balance neto (ha)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#6B8B78]/15">
              {classNetBalances.balances.map((b) => (
                <tr key={b.code} className="hover:bg-[#D9D1B8]/50">
                  <td className="py-1.5 px-3">
                    <span className="inline-flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: b.hex_color }} />
                      <span>{b.name_es}</span>
                    </span>
                  </td>
                  <td className="py-1.5 px-3 text-right tabular-nums">{b.areaFrom.toLocaleString('es-MX', { maximumFractionDigits: 1 })}</td>
                  <td className="py-1.5 px-3 text-right tabular-nums">{b.areaTo.toLocaleString('es-MX', { maximumFractionDigits: 1 })}</td>
                  <td
                    className={`py-1.5 px-3 text-right font-semibold tabular-nums ${
                      b.delta > 0 ? 'text-[#355044]' : b.delta < 0 ? 'text-[#E0643A]' : 'text-[#6B8B78]'
                    }`}
                  >
                    {b.delta >= 0 ? '+' : ''}
                    {b.delta.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
