import { useCallback, useState } from "react";
import { useTooltip } from "@visx/tooltip";

export interface ScatterTooltipData {
  source_id?: string;
  x: number;
  y: number;
  xLabel: string;
  yLabel: string;
  extra?: Record<string, unknown>;
}

export function useScatterTooltip() {
  const { tooltipData, tooltipLeft, tooltipTop, tooltipOpen, showTooltip, hideTooltip } =
    useTooltip<ScatterTooltipData>();
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const handleHover = useCallback(
    (data: ScatterTooltipData, idx: number, event: React.MouseEvent) => {
      setHoveredIdx(idx);
      showTooltip({
        tooltipData: data,
        tooltipLeft: event.clientX,
        tooltipTop: event.clientY,
      });
    },
    [showTooltip],
  );

  const handleLeave = useCallback(() => {
    setHoveredIdx(null);
    hideTooltip();
  }, [hideTooltip]);

  return {
    tooltipData,
    tooltipLeft,
    tooltipTop,
    tooltipOpen,
    hoveredIdx,
    handleHover,
    handleLeave,
  };
}
