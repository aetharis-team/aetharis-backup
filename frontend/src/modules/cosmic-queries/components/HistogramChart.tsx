import { useMemo, useState, useCallback } from "react";
import { scaleLinear } from "@visx/scale";
import { Group } from "@visx/group";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { Bar } from "@visx/shape";
import { useTranslation } from "react-i18next";
import { useCosmicSelectionStore, useIsSelectionActive } from "../store/selectionStore";
import { gaussianKDE, silvermanBandwidth } from "../utils/astronomyUtils";
import { findSourceId } from "../utils/sourceUtils";
import type { CatalogRow } from "../types";
import { getNumericColumns, computeBins, computeStats } from "../utils/dataTransformUtils";
import { createChartDimensions } from "../utils/chartConstants";

interface HistogramChartProps {
  data: CatalogRow[];
}

const { margin: MARGIN, width: WIDTH, height: HEIGHT, innerW: INNER_W, innerH: INNER_H } = createChartDimensions({ height: 400 });

export default function HistogramChart({ data }: HistogramChartProps) {
  const { t } = useTranslation("modules");
  const numericCols = useMemo(() => getNumericColumns(data), [data]);
  const [selectedColumn, setSelectedColumn] = useState<string>(numericCols[0] ?? "");
  const [nBins, setNBins] = useState(30);
  const [showKDE, setShowKDE] = useState(true);

  const selectedSourceIds = useCosmicSelectionStore((s) => s.selectedSourceIds);
  const isSelectionActive = useIsSelectionActive();

  // Extract values
  const { allValues, selectedValues } = useMemo(() => {
    const all: number[] = [];
    const sel: number[] = [];
    for (const row of data) {
      const val = row[selectedColumn];
      if (typeof val !== "number" || !isFinite(val)) continue;
      all.push(val);
      const id = findSourceId(row);
      if (id && id in selectedSourceIds) {
        sel.push(val);
      }
    }
    return { allValues: all, selectedValues: sel };
  }, [data, selectedColumn, selectedSourceIds]);

  const bins = useMemo(() => computeBins(allValues, selectedValues, nBins), [allValues, selectedValues, nBins]);
  const stats = useMemo(() => allValues.length > 0 ? computeStats(allValues) : null, [allValues]);

  // KDE curves
  const kdeAll = useMemo(() => {
    if (!showKDE || allValues.length < 2) return [];
    const bw = silvermanBandwidth(allValues);
    return bw > 0 ? gaussianKDE(allValues, bw) : [];
  }, [showKDE, allValues]);

  const kdeSelected = useMemo(() => {
    if (!showKDE || !isSelectionActive || selectedValues.length < 2) return [];
    const bw = silvermanBandwidth(selectedValues);
    return bw > 0 ? gaussianKDE(selectedValues, bw) : [];
  }, [showKDE, isSelectionActive, selectedValues]);

  // Scales
  const xScale = useMemo(() => {
    if (bins.length === 0) return scaleLinear<number>({ domain: [0, 1], range: [0, INNER_W] });
    return scaleLinear<number>({
      domain: [bins[0]!.x0, bins[bins.length - 1]!.x1],
      range: [0, INNER_W],
    });
  }, [bins]);

  const maxCount = useMemo(() => Math.max(...bins.map((b) => b.countAll), 1), [bins]);
  const yScale = useMemo(
    () => scaleLinear<number>({ domain: [0, maxCount * 1.1], range: [INNER_H, 0] }),
    [maxCount],
  );

  // KDE y-scale (separate, overlaid)
  const maxKDE = useMemo(() => {
    const allMax = kdeAll.length > 0 ? Math.max(...kdeAll.map((p) => p.y)) : 0;
    const selMax = kdeSelected.length > 0 ? Math.max(...kdeSelected.map((p) => p.y)) : 0;
    return Math.max(allMax, selMax, 1e-10);
  }, [kdeAll, kdeSelected]);

  const kdeYScale = useMemo(
    () => scaleLinear<number>({ domain: [0, maxKDE * 1.1], range: [INNER_H, 0] }),
    [maxKDE],
  );

  const handleColumnChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    setSelectedColumn(e.target.value);
  }, []);

  if (numericCols.length === 0) {
    return <p className="py-8 text-center text-sm text-text-tertiary">{t("cosmicQueries.diagram.insufficientData")}</p>;
  }

  return (
    <div>
      {/* Controls */}
      <div className="mb-2 flex flex-wrap items-center gap-3">
        <select
          value={selectedColumn}
          onChange={handleColumnChange}
          className="rounded border border-graphite bg-obsidian px-2 py-1 text-xs text-text-primary"
        >
          {numericCols.map((col) => (
            <option key={col} value={col}>{col}</option>
          ))}
        </select>

        <label className="flex items-center gap-1 text-xs text-text-secondary">
          Bins:
          <input
            type="range"
            min={10}
            max={100}
            value={nBins}
            onChange={(e) => setNBins(Number(e.target.value))}
            className="w-20 accent-stellar"
          />
          <span className="w-6 text-right">{nBins}</span>
        </label>

        <label className="flex items-center gap-1 text-xs text-text-secondary cursor-pointer">
          <input type="checkbox" checked={showKDE} onChange={(e) => setShowKDE(e.target.checked)} className="accent-stellar" />
          KDE
        </label>
      </div>

      {/* Stats */}
      {stats && (
        <div className="mb-2 flex gap-4 text-xs text-text-tertiary">
          <span>med: {stats.median.toPrecision(4)}</span>
          <span>std: {stats.std.toPrecision(4)}</span>
          <span>min: {stats.min.toPrecision(4)}</span>
          <span>max: {stats.max.toPrecision(4)}</span>
        </div>
      )}

      <svg width={WIDTH} height={HEIGHT}>
        <rect width={WIDTH} height={HEIGHT} fill="#0a0a0f" rx={4} />
        <Group left={MARGIN.left} top={MARGIN.top}>
          {/* All-data bars (grey) */}
          {bins.map((bin, i) => {
            const x = xScale(bin.x0);
            const barWidth = xScale(bin.x1) - xScale(bin.x0) - 1;
            const barHeight = INNER_H - yScale(bin.countAll);
            return (
              <Bar
                key={`all-${i}`}
                x={x}
                y={yScale(bin.countAll)}
                width={Math.max(1, barWidth)}
                height={barHeight}
                fill="#555"
                opacity={0.5}
              />
            );
          })}

          {/* Selected-data bars (gold) */}
          {isSelectionActive && bins.map((bin, i) => {
            if (bin.countSelected === 0) return null;
            const x = xScale(bin.x0);
            const barWidth = xScale(bin.x1) - xScale(bin.x0) - 1;
            const barHeight = INNER_H - yScale(bin.countSelected);
            return (
              <Bar
                key={`sel-${i}`}
                x={x}
                y={yScale(bin.countSelected)}
                width={Math.max(1, barWidth)}
                height={barHeight}
                fill="#ffd700"
                opacity={0.7}
              />
            );
          })}

          {/* KDE overlay - all data */}
          {kdeAll.length > 1 && (
            <path
              d={kdeAll.map((p, i) => `${i === 0 ? "M" : "L"} ${xScale(p.x)} ${kdeYScale(p.y)}`).join(" ")}
              fill="none"
              stroke="#888"
              strokeWidth={1.5}
              opacity={0.8}
            />
          )}

          {/* KDE overlay - selected data */}
          {kdeSelected.length > 1 && (
            <path
              d={kdeSelected.map((p, i) => `${i === 0 ? "M" : "L"} ${xScale(p.x)} ${kdeYScale(p.y)}`).join(" ")}
              fill="none"
              stroke="#ffd700"
              strokeWidth={1.5}
              opacity={0.9}
            />
          )}

          {/* Axes */}
          <AxisBottom scale={xScale} top={INNER_H} stroke="#444" tickStroke="#444" tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "middle" }} label={selectedColumn} labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }} labelOffset={15} />
          <AxisLeft scale={yScale} stroke="#444" tickStroke="#444" tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "end" }} label="Count" labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }} labelOffset={40} />
        </Group>
      </svg>
    </div>
  );
}
