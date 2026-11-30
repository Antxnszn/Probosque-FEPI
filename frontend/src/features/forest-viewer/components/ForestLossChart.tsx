import React, { useMemo, useState } from 'react';
import { ShieldAlert, BarChart3 } from 'lucide-react';
import type { LossStatsResponse } from '../types/forest';

interface ForestLossChartProps {
  lossStats: LossStatsResponse;
  selectedYear: number;
  onSelectYear?: (year: number) => void;
}

export const ForestLossChart: React.FC<ForestLossChartProps> = ({
  lossStats,
  selectedYear,
  onSelectYear,
}) => {
  const [hoveredYear, setHoveredYear] = useState<number | null>(null);

  const points = useMemo(() => {
    return [...(lossStats.series || [])]
      .sort((a, b) => a.year - b.year)
      .map((s) => ({
        year: s.year,
        lossHa: s.gross_tree_cover_loss_ha !== undefined ? s.gross_tree_cover_loss_ha : null,
      }));
  }, [lossStats.series]);

  const validPoints = points.filter((p): p is { year: number; lossHa: number } => p.lossHa !== null);
  const totalAccumulatedHa = validPoints.reduce((acc, p) => acc + p.lossHa, 0);
  const peakPoint =
    validPoints.length > 0
      ? validPoints.reduce((best, cur) => (cur.lossHa > best.lossHa ? cur : best), validPoints[0])
      : null;

  const maxLoss = validPoints.length > 0 ? Math.max(...validPoints.map((p) => p.lossHa), 1) : 100;
  const yDomainMax = maxLoss * 1.15;

  const svgWidth = 620;
  const svgHeight = 190;
  const padLeft = 52;
  const padRight = 16;
  const padTop = 16;
  const padBottom = 28;
  const plotW = svgWidth - padLeft - padRight;
  const plotH = svgHeight - padTop - padBottom;

  const barSlotW = points.length > 0 ? plotW / points.length : plotW;
  const barW = Math.max(8, barSlotW * 0.64);

  const inspectYear = hoveredYear ?? selectedYear;
  const inspected = points.find((p) => p.year === inspectYear);

  return (
    <div className="space-y-3 animate-fadeIn">
      {/* Mandatory Scientific Disclaimer Banner (RN-05, RN-06, HU-VIS-09, HU-VIS-16) */}
      <div className="rounded-2xl bg-[#F9DFD5]/80 border border-[#E0643A]/30 px-4 py-2.5 text-xs text-[#1B2A24] flex items-start gap-2.5">
        <ShieldAlert className="w-4 h-4 text-[#E0643A] shrink-0 mt-0.5" />
        <div className="leading-relaxed">
          <strong className="text-[#E0643A]">
            Aviso científico obligatorio (Umbral de copa ≥ {lossStats.canopy_threshold_pct || 30}% · Hansen GFC v1.13):
          </strong>{' '}
          {lossStats.scientific_disclaimer ||
            'La pérdida bruta de cobertura arbórea mide perturbaciones del dosel arbóreo y NO equivale automáticamente a deforestación neta ni a cambio definitivo de uso del suelo. Estas cifras son independientes y no se suman ni restan con el stock anual de MapBiomas.'}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Left 2 Columns: SVG Annual Bar Chart (2010–2025) */}
        <div className="lg:col-span-2 rounded-2xl bg-[#F4F1EA] p-4 space-y-3 shadow-inner">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="text-xs font-semibold text-[#1B2A24] flex items-center gap-1.5">
              <BarChart3 className="w-4 h-4 text-[#E0643A]" />
              <span>Pérdida Bruta Anual de Dosel Arbóreo (2010–2025)</span>
            </span>
            <span className="text-[11px] font-semibold bg-[#F9DFD5] text-[#E0643A] px-2.5 py-0.5 rounded-full">
              Hansen / UMD / GLAD v1.13 · CC BY 4.0
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2.5 rounded-xl bg-[#EAE4D3] p-2.5 text-xs">
            <div>
              <span className="text-[10px] text-[#6B8B78] block">Acumulado bruto (2010–2025)</span>
              <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#E0643A] tabular-nums">
                {totalAccumulatedHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
              </strong>
            </div>
            <div>
              <span className="text-[10px] text-[#6B8B78] block">Año de mayor perturbación</span>
              <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24] tabular-nums">
                {peakPoint ? `${peakPoint.year} (${peakPoint.lossHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha)` : '—'}
              </strong>
            </div>
            <div>
              <span className="text-[10px] text-[#6B8B78] block">Umbral de referencia (2000)</span>
              <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#355044] tabular-nums">
                Dosel ≥ {lossStats.canopy_threshold_pct || 30}%
              </strong>
            </div>
          </div>

          <svg
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="w-full h-44 overflow-visible select-none"
            role="img"
            aria-label="Gráfica de barras anuales de pérdida bruta de cobertura arbórea 2010 a 2025"
          >
            {[0, 0.5, 1].map((ratio) => {
              const yVal = ratio * yDomainMax;
              const yPos = padTop + plotH - ratio * plotH;
              return (
                <g key={ratio}>
                  <line
                    x1={padLeft}
                    y1={yPos}
                    x2={svgWidth - padRight}
                    y2={yPos}
                    stroke="#6B8B78"
                    strokeOpacity={0.2}
                    strokeDasharray="3 3"
                  />
                  <text
                    x={padLeft - 6}
                    y={yPos + 3.5}
                    textAnchor="end"
                    className="fill-[#6B8B78] text-[10px] tabular-nums"
                  >
                    {Math.round(yVal).toLocaleString('es-MX')}
                  </text>
                </g>
              );
            })}

            {points.map((pt, idx) => {
              const slotX = padLeft + idx * barSlotW;
              const barX = slotX + (barSlotW - barW) / 2;
              const val = pt.lossHa ?? 0;
              const barH = pt.lossHa !== null ? Math.max(2, (val / yDomainMax) * plotH) : 0;
              const barY = padTop + plotH - barH;
              const isSelected = pt.year === selectedYear;
              const isHovered = pt.year === hoveredYear;
              const showTick = idx % 2 === 0 || idx === points.length - 1;

              return (
                <g
                  key={pt.year}
                  className="cursor-pointer"
                  onClick={() => onSelectYear?.(pt.year)}
                  onMouseEnter={() => setHoveredYear(pt.year)}
                  onMouseLeave={() => setHoveredYear(null)}
                >
                  {pt.lossHa !== null && (
                    <rect
                      x={barX}
                      y={barY}
                      width={barW}
                      height={barH}
                      rx={4}
                      fill={isSelected ? '#1B2A24' : isHovered ? '#c9532b' : '#E0643A'}
                    />
                  )}
                  {showTick && (
                    <text
                      x={slotX + barSlotW / 2}
                      y={svgHeight - 8}
                      textAnchor="middle"
                      className={`text-[10px] tabular-nums ${
                        isSelected ? 'fill-[#1B2A24] font-bold' : 'fill-[#6B8B78]'
                      }`}
                    >
                      {pt.year}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>

          {inspected && (
            <div className="flex items-center justify-between text-[11px] text-[#6B8B78] pt-1 border-t border-[#6B8B78]/15">
              <span>
                Año inspeccionado: <strong className="text-[#1B2A24]">{inspected.year}</strong>
              </span>
              <span className="font-semibold text-[#E0643A] tabular-nums">
                {inspected.lossHa !== null
                  ? `${inspected.lossHa.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha de pérdida bruta`
                  : 'Pendiente de ingesta'}
              </span>
            </div>
          )}
        </div>

        {/* Right Column: Accessible Annual Table */}
        <div className="rounded-2xl bg-[#F4F1EA] p-4 space-y-2.5 shadow-inner flex flex-col">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#1B2A24]">Serie anual Hansen (ha)</span>
            <span className="text-[10px] font-semibold bg-[#F9DFD5] text-[#E0643A] px-2 py-0.5 rounded-full">
              2010–2025
            </span>
          </div>

          <div className="max-h-52 overflow-y-auto rounded-xl border border-[#6B8B78]/15 bg-[#EAE4D3]">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="sticky top-0 bg-[#D9D1B8] text-[#1B2A24] text-[11px]">
                <tr>
                  <th className="py-1.5 px-3 font-semibold">Año</th>
                  <th className="py-1.5 px-3 font-semibold text-right">Pérdida bruta (ha)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#6B8B78]/15">
                {points.map((pt) => {
                  const active = pt.year === selectedYear;
                  return (
                    <tr
                      key={pt.year}
                      onClick={() => onSelectYear?.(pt.year)}
                      className={`cursor-pointer transition-colors ${
                        active ? 'bg-[#E0643A] text-white font-semibold' : 'hover:bg-[#D9D1B8]/60 text-[#1B2A24]'
                      }`}
                    >
                      <td className="py-1.5 px-3 tabular-nums">{pt.year}</td>
                      <td className="py-1.5 px-3 text-right tabular-nums">
                        {pt.lossHa !== null
                          ? pt.lossHa.toLocaleString('es-MX', { maximumFractionDigits: 2 })
                          : 'Sin dato'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
