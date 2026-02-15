import { useTranslation } from "react-i18next";
import { Card } from "@/shared/components";
import type { OrbitalInfoResponse } from "../types";

interface OrbitalInfoPanelProps {
  data?: OrbitalInfoResponse | null;
  isLoading?: boolean;
}

export default function OrbitalInfoPanel({ data, isLoading }: OrbitalInfoPanelProps) {
  const { t } = useTranslation("modules");

  function formatValue(val: number | null, unit: string, decimals = 2): string {
    if (val === null) return t("globe3d.orbital.na");
    return `${val.toFixed(decimals)} ${unit}`;
  }
  if (!data && !isLoading) {
    return (
      <Card className="text-center text-text-secondary text-sm py-6">
        {t("globe3d.orbital.selectSatellite")}
      </Card>
    );
  }

  if (isLoading) {
    return (
      <Card className="text-center text-text-secondary text-sm py-6">
        {t("globe3d.orbital.loading")}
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
        {t("globe3d.orbital.title")} {data!.norad_id}
      </h4>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        <dt className="text-text-secondary">{t("globe3d.orbital.orbitType")}</dt>
        <dd className="text-text-primary">{data!.orbit_type ?? t("globe3d.orbital.na")}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.inclination")}</dt>
        <dd className="text-text-primary">{formatValue(data!.inclination_deg, t("globe3d.orbital.deg"))}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.eccentricity")}</dt>
        <dd className="text-text-primary">{data!.eccentricity !== null ? data!.eccentricity.toFixed(6) : t("globe3d.orbital.na")}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.period")}</dt>
        <dd className="text-text-primary">{formatValue(data!.period_minutes, t("globe3d.orbital.min"))}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.altitudeApprox")}</dt>
        <dd className="text-text-primary">{formatValue(data!.altitude_km_approx, t("globe3d.orbital.km"), 1)}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.raan")}</dt>
        <dd className="text-text-primary">{formatValue(data!.raan_deg, t("globe3d.orbital.deg"))}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.argPerigee")}</dt>
        <dd className="text-text-primary">{formatValue(data!.arg_perigee_deg, t("globe3d.orbital.deg"))}</dd>

        <dt className="text-text-secondary">{t("globe3d.orbital.meanMotion")}</dt>
        <dd className="text-text-primary">{formatValue(data!.mean_motion_rev_day, t("globe3d.orbital.revDay"), 4)}</dd>
      </dl>
    </Card>
  );
}
