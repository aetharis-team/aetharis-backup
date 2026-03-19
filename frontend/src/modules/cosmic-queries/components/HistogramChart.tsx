import { useMemo, useState, useCallback } from "react";
import { scaleLinear } from "@visx/scale";
import { Group } from "@visx/group";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { Bar } from "@visx/shape";
import { useTranslation } from "react-i18next";
import { useCosmicSelectionStore, useIsSelectionActive } from "../store/selectionStore";
import { gaussianKDE, silvermanBandwidth } from "../utils/astronomyUtils";

interface HistogramChartProps {
  data: Record<string, unknown>[];
}

const MARGIN = { top: 20, right: 20, bottom: 50, left: 60 };
const WIDTH = 650;
const HEIGHT = 400;
const INNER_W = WIDTH - MARGIN.left - MARGIN.right;
const INNER_H = HEIGHT - MARGIN.top - MARGIN.bottom;
const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}

function getNumericColumns(data: Record<string, unknown>[]): string[] {
  if (data.length === 0) return [];
  const first = data[0];
  if (!first) return [];
  return Object.keys(first).filter((key) => {
    if (SOURCE_ID_KEYS.includes(key)) return false;
    const val = first[key];
    return typeof val === "number" && isFinite(val);
  });
}

interface BinData {
  x0: number;
  x1: number;
  countAll: number;
  countSelected: number;
}

function computeBins(values: number[], selectedValues: number[], nBins: number): BinData[] {
  if (values.length === 0) return [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  if (min === max) return [{ x0: min - 0.5, x1: max + 0.5, countAll: values.length, countSelected: selectedValues.length }];

  const binWidth = (max - min) / nBins;
  const bins: BinData[] = [];
  for (let i = 0; i < nBins; i++) {
    bins.push({ x0: min + i * binWidth, x1: min + (i + 1) * binWidth, countAll: 0, countSelected: 0 });
  }

  for (const v of values) {
    const idx = Math.min(Math.floor((v - min) / binWidth), nBins - 1);
    bins[idx]!.countAll++;
  }
  for (const v of selectedValues) {
    const idx = Math.min(Math.floor((v - min) / binWidth), nBins - 1);
    bins[idx]!.countSelected++;
  }

  return bins;
}

function computeStats(values: number[]): { median: number; std: number; min: number; max: number } {
  const sorted = [...values].sort((a, b) => a - b);
  const n = sorted.length;
  const median = n % 2 === 0 ? ((sorted[n / 2 - 1]! + sorted[n / 2]!) / 2) : sorted[Math.floor(n / 2)]!;
  const mean = values.reduce((a, b) => a + b, 0) / n;
  const variance = values.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1);
  return { median, std: Math.sqrt(variance), min: sorted[0]!, max: sorted[n - 1]! };
}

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

  if (numericCols.length === 0) {
    return <p className="py-8 text-center text-sm text-text-tertiary">{t("cosmicQueries.diagram.insufficientData")}</p>;
  }

  const handleColumnChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    setSelectedColumn(e.target.value);
  }, []);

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
