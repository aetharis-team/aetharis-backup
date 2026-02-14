import { Card, Badge } from "@/shared/components";
import type { DensityAnalysis } from "../types";

interface DensityAnalysisCardProps {
  density: DensityAnalysis;
}

const levelVariant: Record<string, "success" | "warning" | "info" | "danger"> = {
  low: "success",
  moderate: "warning",
  elevated: "info",
  high: "danger",
};

export default function DensityAnalysisCard({ density }: DensityAnalysisCardProps) {
  return (
    <Card>
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-sm font-medium text-text-secondary">Orbital Density Analysis</h3>
        <Badge variant={levelVariant[density.risk_level] ?? "info"} size="sm">
          {density.risk_level}
        </Badge>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.total_objects}</p>
          <p className="text-xs text-text-secondary">Total Objects</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.debris_count}</p>
          <p className="text-xs text-text-secondary">Debris</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.satellite_count}</p>
          <p className="text-xs text-text-secondary">Satellites</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.rocket_body_count}</p>
          <p className="text-xs text-text-secondary">Rocket Bodies</p>
        </div>
      </div>
      <div className="mt-3 space-y-1 text-xs text-text-tertiary">
        <p>Altitude band: {density.altitude_band}</p>
        <p>Density: {density.density_per_1000km3.toFixed(4)} obj/1000 km3</p>
      </div>
    </Card>
  );
}
