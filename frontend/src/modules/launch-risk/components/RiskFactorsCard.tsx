import { Card } from "@/shared/components";
import type { RiskFactors } from "../types";

interface RiskFactorsCardProps {
  factors: RiskFactors;
}

const FACTOR_CONFIG = [
  { key: "debris_density" as const, label: "Debris Density", max: 25 },
  { key: "collision_probability" as const, label: "Collision Probability", max: 30 },
  { key: "conjunction_events" as const, label: "Conjunction Events", max: 20 },
  { key: "orbital_congestion" as const, label: "Orbital Congestion", max: 15 },
  { key: "temporal" as const, label: "Temporal", max: 10 },
];

function barColor(value: number, max: number): string {
  const ratio = value / max;
  if (ratio > 0.75) return "bg-flare";
  if (ratio > 0.5) return "bg-caution";
  return "bg-emission";
}

export default function RiskFactorsCard({ factors }: RiskFactorsCardProps) {
  return (
    <Card>
      <h3 className="mb-4 text-sm font-medium text-text-secondary">Risk Factors</h3>
      <div className="space-y-3">
        {FACTOR_CONFIG.map(({ key, label, max }) => {
          const value = factors[key];
          const pct = Math.min((value / max) * 100, 100);
          return (
            <div key={key}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-text-secondary">{label}</span>
                <span className="font-data text-text-tertiary">
                  {value.toFixed(1)} / {max}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-graphite">
                <div
                  className={`h-full rounded-full transition-all ${barColor(value, max)}`}
                  style={{ width: `${pct}%` }}
                  role="progressbar"
                  aria-valuenow={value}
                  aria-valuemin={0}
                  aria-valuemax={max}
                  aria-label={label}
                />
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-4 flex items-center justify-between border-t border-graphite pt-3">
        <span className="text-sm font-medium text-text-secondary">Total</span>
        <span className="font-data text-lg text-text-primary">{factors.total.toFixed(1)} / 100</span>
      </div>
    </Card>
  );
}
