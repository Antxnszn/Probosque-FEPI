import React, { useMemo, useState } from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';
import type { AnnualStatsSeries, LegendClass } from '../types/forest';

interface ForestEvolutionChartProps {
  series: AnnualStatsSeries[];
  legendClasses: LegendClass[];
  selectedYear: number;
  compareYearA?: number;
  compareYearB?: number;
  isCompareMode?: boolean;
  onSelectYear?: (year: number) => void;
}

type MetricFilterKey = 'approved' | 'native' | `class_${number}`;

export const ForestEvolutionChart: React.FC<ForestEvolutionChartProps> = ({
  series,
  legendClasses,
  selectedYear,
  compareYearA = 2010,
  compareYearB = 2025,
  isCompareMode = false,
  onSelectYear,
}) => {
  const [selectedMetric, setSelectedMetric] = useState<MetricFilterKey>('approved');
  const [hoveredYear, setHoveredYear] = useState<number | null>(null);

  // Determine classes that have positive area in at least one year of the series
  const availableClasses = useMemo(() => {
    const presentCodes = new Set<number>();
    for (const yr of series) {
      for (const c of yr.classes) {
        if (c.code !== 27 && c.area_ha !== null && c.area_ha !== undefined && c.area_ha > 0) {
          presentCodes.add(c.code);
        }
      }
    }
    if (legendClasses.length > 0) {
      return legendClasses.filter((lc) => presentCodes.has(lc.code));
    }
    const fallbackMap = new Map<number, { code: number; name_es: string; hex_color: string }>();
    for (const yr of series) {
      for (const c of yr.classes) {
        if (presentCodes.has(c.code) && !fallbackMap.has(c.code)) {
          fallbackMap.set(c.code, { code: c.code, name_es: c.name_es, hex_color: c.hex_color });
        }
      }
    }
    return Array.from(fallbackMap.values());
  }, [series, legendClasses]);

  const metricMeta = useMemo(() => {
    if (selectedMetric === 'approved') {
      return {
        label: 'Cobertura Forestal Aprobada (probosque-v1.0)',
        color: '#355044',
      };
    }
    if (selectedMetric === 'native') {
      return {
        label: 'Bosque Nativo Exclusivo (clases 88, 89 y 3)',
        color: '#329c5a',
      };
    }
    const code = Number(selectedMetric.replace('class_', ''));
    const found = availableClasses.find((c) => c.code === code);
    return {
      label: found ? `${found.name_es} (código ${found.code})` : `Clase ${code}`,
      color: found?.hex_color || '#355044',
    };
  }, [selectedMetric, availableClasses]);

  // Extract ordered 2010-2025 points preserving null when un-ingested (RN-08)
  const points = useMemo(() => {
    const sorted = [...series].sort((a, b) => a.year - b.year);
    return sorted.map((s) => {
      let valueHa: number | null = null;
      if (selectedMetric === 'approved') {
        valueHa = s.total_forest_approved_ha ?? null;
      } else if (selectedMetric === 'native') {
        if (s.native_forest_ha !== undefined && s.native_forest_ha !== null) {
          valueHa = s.native_forest_ha;
        } else if (s.total_forest_approved_ha !== null && s.total_forest_approved_ha !== undefined) {
          valueHa = s.classes
            .filter((c) => c.is_forest_approved && c.code !== 9)
            .reduce((acc, c) => acc + (c.area_ha || 0), 0);
        }
      } else {
        const code = Number(selectedMetric.replace('class_', ''));
        const cls = s.classes.find((c) => c.code === code);
        valueHa = cls?.area_ha !== undefined ? cls.area_ha : null;
      }
      return { year: s.year, valueHa };
    });
  }, [series, selectedMetric]);

  const periodStartYear = isCompareMode ? Math.min(compareYearA, compareYearB) : 2010;
  const periodEndYear = isCompareMode ? Math.max(compareYearA, compareYearB) : 2025;

  const startPoint = points.find((p) => p.year === periodStartYear);
  const endPoint = points.find((p) => p.year === periodEndYear);
  const startVal = startPoint?.valueHa ?? null;
  const endVal = endPoint?.valueHa ?? null;

  const netChangeHa = startVal !== null && endVal !== null ? endVal - startVal : null;
  // HU-VIS-15 Criterion 3: If base year is 0 or null, show "No aplica / No disponible", never 0% or NaN
  const relativeChangeText =
    startVal === null || endVal === null || startVal <= 0
      ? 'No aplica / No disponible'
      : `${((endVal - startVal) / startVal) * 100 >= 0 ? '+' : ''}${(((endVal - startVal) / startVal) * 100).toFixed(2)}%`;

  // SVG Geometry calculations
  const svgWidth = 620;
  const svgHeight = 195;
  const padLeft = 58;
  const padRight = 18;
  const padTop = 18;
  const padBottom = 30;
  const plotW = svgWidth - padLeft - padRight;
  const plotH = svgHeight - padTop - padBottom;

  const validValues = points.map((p) => p.valueHa).filter((v): v is number => v !== null);
  const minVal = validValues.length > 0 ? Math.min(...validValues) : 0;
  const maxVal = validValues.length > 0 ? Math.max(...validValues) : 100;
  const rangeSpan = maxVal - minVal;
  const yDomainMin = rangeSpan > 0 ? Math.max(0, minVal - rangeSpan * 0.18) : Math.max(0, minVal * 0.9);
  const yDomainMax = rangeSpan > 0 ? maxVal + rangeSpan * 0.18 : maxVal > 0 ? maxVal * 1.1 : 100;
  const ySpan = Math.max(1, yDomainMax - yDomainMin);

  const getX = (idx: number) =>
    points.length > 1 ? padLeft + (idx / (points.length - 1)) * plotW : padLeft + plotW / 2;
  const getY = (val: number) => padTop + plotH - ((val - yDomainMin) / ySpan) * plotH;

  // Build SVG path breaking cleanly on null segments
  const linePath = useMemo(() => {
    let d = '';
    let penDown = false;
    points.forEach((pt, idx) => {
      if (pt.valueHa === null) {
        penDown = false;
        return;
      }
      const x = getX(idx);
      const y = getY(pt.valueHa);
      if (!penDown) {
        d += `M ${x.toFixed(1)} ${y.toFixed(1)} `;
        penDown = true;
      } else {
        d += `L ${x.toFixed(1)} ${y.toFixed(1)} `;
      }
    });
    return d.trim();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [points, yDomainMin, yDomainMax]);

  const activeInspectYear = hoveredYear ?? selectedYear;
  const inspectedPoint = points.find((p) => p.year === activeInspectYear);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 animate-fadeIn">
      {/* Left 2 Columns: Interactive SVG Evolution Chart + Net Change Summary */}
      <div className="lg:col-span-2 rounded-2xl bg-[#F4F1EA] p-4 space-y-3 shadow-inner flex flex-col justify-between">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <span className="text-xs font-semibold text-[#1B2A24] block">
              Historial de Evolución Territorial (2010–2025)
            </span>
            <span className="text-[11px] text-[#6B8B78]">
              Haz clic en cualquier año de la gráfica o tabla para sincronizar el mapa
            </span>
          </div>

          <select
            aria-label="Seleccionar serie de cobertura"
            value={selectedMetric}
            onChange={(e) => setSelectedMetric(e.target.value as MetricFilterKey)}
            className="rounded-xl bg-[#EAE4D3] border border-[#6B8B78]/25 px-3 py-1.5 text-xs font-medium text-[#1B2A24] focus:outline-none"
          >
            <option value="approved">Cobertura Forestal Aprobada (probosque-v1.0)</option>
            <option value="native">Bosque Nativo Exclusivo (88, 89, 3)</option>
            {availableClasses.map((c) => (
              <option key={c.code} value={`class_${c.code}`}>
                {c.name_es} ({c.code})
              </option>
            ))}
          </select>
        </div>

        {/* Period Net Change Strip */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 rounded-xl bg-[#EAE4D3] p-2.5 text-xs">
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Año inicial ({periodStartYear})</span>
            <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24] tabular-nums">
              {startVal !== null ? `${Math.round(startVal).toLocaleString('es-MX')} ha` : 'Sin dato'}
            </strong>
          </div>
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Año final ({periodEndYear})</span>
            <strong className="font-['Outfit',sans-serif] text-sm font-semibold text-[#1B2A24] tabular-nums">
              {endVal !== null ? `${Math.round(endVal).toLocaleString('es-MX')} ha` : 'Sin dato'}
            </strong>
          </div>
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Cambio neto ({periodStartYear}→{periodEndYear})</span>
            <strong
              className={`font-['Outfit',sans-serif] text-sm font-semibold inline-flex items-center gap-1 tabular-nums ${
                netChangeHa === null
                  ? 'text-[#6B8B78]'
                  : netChangeHa > 0
                  ? 'text-[#355044]'
                  : netChangeHa < 0
                  ? 'text-[#E0643A]'
                  : 'text-[#1B2A24]'
              }`}
            >
              {netChangeHa === null ? (
                'No disponible'
              ) : (
                <>
                  {netChangeHa > 0 ? (
                    <TrendingUp className="w-3.5 h-3.5" />
                  ) : netChangeHa < 0 ? (
                    <TrendingDown className="w-3.5 h-3.5" />
                  ) : (
                    <Minus className="w-3.5 h-3.5" />
                  )}
                  <span>
                    {netChangeHa >= 0 ? '+' : ''}
                    {netChangeHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha
                  </span>
                </>
              )}
            </strong>
          </div>
          <div>
            <span className="text-[10px] text-[#6B8B78] block">Variación porcentual</span>
            <strong
              className={`font-['Outfit',sans-serif] text-sm font-semibold tabular-nums ${
                relativeChangeText.startsWith('+')
                  ? 'text-[#355044]'
                  : relativeChangeText.startsWith('-')
                  ? 'text-[#E0643A]'
                  : 'text-[#6B8B78]'
              }`}
            >
              {relativeChangeText}
            </strong>
          </div>
        </div>

        {/* Responsive SVG Line Chart */}
        <div className="relative w-full">
          <svg
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="w-full h-44 overflow-visible select-none"
            role="img"
            aria-label={`Gráfica de evolución 2010 a 2025 para ${metricMeta.label}`}
          >
            {/* Horizontal Y gridlines */}
            {[0, 0.5, 1].map((ratio) => {
              const yVal = yDomainMin + ratio * ySpan;
              const yPos = getY(yVal);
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

            {/* Continuous Line Path */}
            {linePath && (
              <path
                d={linePath}
                fill="none"
                stroke={metricMeta.color}
                strokeWidth={2.75}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}

            {/* Interactive Annual Points */}
            {points.map((pt, idx) => {
              const x = getX(idx);
              const isSelected = pt.year === selectedYear;
              const isHovered = pt.year === hoveredYear;
              const showYearTick = idx % 3 === 0 || idx === points.length - 1;

              return (
                <g key={pt.year}>
                  {showYearTick && (
                    <text
                      x={x}
                      y={svgHeight - 8}
                      textAnchor="middle"
                      className={`text-[10px] tabular-nums ${
                        isSelected ? 'fill-[#E0643A] font-bold' : 'fill-[#6B8B78]'
                      }`}
                    >
                      {pt.year}
                    </text>
                  )}

                  {pt.valueHa !== null && (
                    <g
                      className="cursor-pointer"
                      onClick={() => onSelectYear?.(pt.year)}
                      onMouseEnter={() => setHoveredYear(pt.year)}
                      onMouseLeave={() => setHoveredYear(null)}
                    >
                      {/* Invisible larger hit target for easy click/tap */}
                      <circle cx={x} cy={getY(pt.valueHa)} r={11} fill="transparent" />
                      {(isSelected || isHovered) && (
                        <circle
                          cx={x}
                          cy={getY(pt.valueHa)}
                          r={7.5}
                          fill="#E0643A"
                          fillOpacity={0.22}
                        />
                      )}
                      <circle
                        cx={x}
                        cy={getY(pt.valueHa)}
                        r={isSelected ? 5 : isHovered ? 4.5 : 3.2}
                        fill={isSelected ? '#E0643A' : metricMeta.color}
                        stroke="#F4F1EA"
                        strokeWidth={1.5}
                      />
                    </g>
                  )}
                </g>
              );
            })}
          </svg>

          {inspectedPoint && (
            <div className="flex items-center justify-between text-[11px] text-[#6B8B78] pt-1 border-t border-[#6B8B78]/15">
              <span>
                Corte inspeccionado: <strong className="text-[#1B2A24]">{inspectedPoint.year}</strong>
              </span>
              <span className="tabular-nums font-semibold text-[#355044]">
                {inspectedPoint.valueHa !== null
                  ? `${inspectedPoint.valueHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })} ha`
                  : 'Pendiente de ingesta'}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Right Column: Accessible Year-by-Year Data Table (2010–2025) */}
      <div className="rounded-2xl bg-[#F4F1EA] p-4 space-y-2.5 shadow-inner flex flex-col">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-[#1B2A24]">Tabla anual accesible (2010–2025)</span>
          <span className="text-[10px] font-semibold bg-[#D9D1B8] text-[#355044] px-2 py-0.5 rounded-full">
            16 cortes
          </span>
        </div>

        <div className="max-h-56 overflow-y-auto rounded-xl border border-[#6B8B78]/15 bg-[#EAE4D3]">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 bg-[#D9D1B8] text-[#1B2A24] text-[11px]">
              <tr>
                <th className="py-1.5 px-2.5 font-semibold">Año</th>
                <th className="py-1.5 px-2.5 font-semibold text-right">Superficie (ha)</th>
                <th className="py-1.5 px-2.5 font-semibold text-right">Var. anual</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#6B8B78]/15">
              {points.map((pt, idx) => {
                const prevVal = idx > 0 ? points[idx - 1].valueHa : null;
                const diff =
                  pt.valueHa !== null && prevVal !== null ? pt.valueHa - prevVal : null;
                const isActiveRow = pt.year === selectedYear;
                return (
                  <tr
                    key={pt.year}
                    onClick={() => onSelectYear?.(pt.year)}
                    className={`cursor-pointer transition-colors ${
                      isActiveRow
                        ? 'bg-[#355044] text-[#F4F1EA] font-semibold'
                        : 'hover:bg-[#D9D1B8]/60 text-[#1B2A24]'
                    }`}
                  >
                    <td className="py-1.5 px-2.5 tabular-nums">{pt.year}</td>
                    <td className="py-1.5 px-2.5 text-right tabular-nums">
                      {pt.valueHa !== null
                        ? pt.valueHa.toLocaleString('es-MX', { maximumFractionDigits: 1 })
                        : 'Sin dato'}
                    </td>
                    <td
                      className={`py-1.5 px-2.5 text-right tabular-nums text-[11px] ${
                        isActiveRow
                          ? 'text-[#B9C8B2]'
                          : diff === null
                          ? 'text-[#6B8B78]'
                          : diff > 0
                          ? 'text-[#355044]'
                          : diff < 0
                          ? 'text-[#E0643A]'
                          : 'text-[#6B8B78]'
                      }`}
                    >
                      {diff === null
                        ? '—'
                        : `${diff >= 0 ? '+' : ''}${diff.toLocaleString('es-MX', { maximumFractionDigits: 1 })}`}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
