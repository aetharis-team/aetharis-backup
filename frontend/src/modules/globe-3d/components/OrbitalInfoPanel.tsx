import { Card } from "@/shared/components";
import type { OrbitalInfoResponse } from "../types";

interface OrbitalInfoPanelProps {
  data?: OrbitalInfoResponse | null;
  isLoading?: boolean;
}

function formatValue(val: number | null, unit: string, decimals = 2): string {
  if (val === null) return "N/A";
  return `${val.toFixed(decimals)} ${unit}`;
}

export default function OrbitalInfoPanel({ data, isLoading }: OrbitalInfoPanelProps) {
  if (!data && !isLoading) {
    return (
      <Card className="text-center text-text-secondary text-sm py-6">
        Select a satellite to view orbital information
      </Card>
    );
  }

  if (isLoading) {
    return (
      <Card className="text-center text-text-secondary text-sm py-6">
        Loading orbital data...
      </Card>
    );
  }

  if (data?.error) {
    return (
      <Card className="text-sm">
        <p className="text-flare">{data.error}</p>
      </Card>
    );
  }

  return (
    <Card>
      <h4 className="text-sm font-semibold text-text-primary mb-3">
        Orbital Parameters -- NORAD {data!.norad_id}
      </h4>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        <dt className="text-text-secondary">Orbit Type</dt>
        <dd className="text-text-primary">{data!.orbit_type ?? "N/A"}</dd>

        <dt className="text-text-secondary">Inclination</dt>
        <dd className="text-text-primary">{formatValue(data!.inclination_deg, "deg")}</dd>

        <dt className="text-text-secondary">Eccentricity</dt>
        <dd className="text-text-primary">{data!.eccentricity !== null ? data!.eccentricity.toFixed(6) : "N/A"}</dd>

        <dt className="text-text-secondary">Period</dt>
        <dd className="text-text-primary">{formatValue(data!.period_minutes, "min")}</dd>

        <dt className="text-text-secondary">Altitude (approx)</dt>
        <dd className="text-text-primary">{formatValue(data!.altitude_km_approx, "km", 1)}</dd>

        <dt className="text-text-secondary">RAAN</dt>
        <dd className="text-text-primary">{formatValue(data!.raan_deg, "deg")}</dd>

        <dt className="text-text-secondary">Arg. Perigee</dt>
        <dd className="text-text-primary">{formatValue(data!.arg_perigee_deg, "deg")}</dd>

        <dt className="text-text-secondary">Mean Motion</dt>
        <dd className="text-text-primary">{formatValue(data!.mean_motion_rev_day, "rev/day", 4)}</dd>
      </dl>
    </Card>
  );
}
