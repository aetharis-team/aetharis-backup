import { useTranslation } from "react-i18next";
import { Card } from "@/shared/components";
import type { OrbitalInfoResponse } from "@/api/types";
import type { GroundTrackSettings } from "../types";

interface OrbitalInfoPanelProps {
  data?: OrbitalInfoResponse | null;
  isLoading?: boolean;
  groundTrackSettings?: GroundTrackSettings;
  onGroundTrackSettingsChange?: (settings: GroundTrackSettings) => void;
  groundTrackLoading?: boolean;
}

export default function OrbitalInfoPanel({
  data,
  isLoading,
  groundTrackSettings,
  onGroundTrackSettingsChange,
  groundTrackLoading,
}: OrbitalInfoPanelProps) {
  const { t } = useTranslation("modules");

  function formatValue(val: number | null | undefined, unit: string, decimals = 2): string {
    if (val == null) return t("globe3d.orbital.na");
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
        <dd className="text-text-primary">{data!.eccentricity != null ? data!.eccentricity.toFixed(6) : t("globe3d.orbital.na")}</dd>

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

      {groundTrackSettings && onGroundTrackSettingsChange && (
        <div className="mt-4 pt-3 border-t border-graphite space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-text-primary">
              {t("globe3d.orbital.groundTrack")}
            </span>
            {groundTrackLoading && (
              <span className="text-xs text-text-secondary">
                {t("globe3d.orbital.groundTrackLoading")}
              </span>
            )}
          </div>

          <div className="flex items-center gap-3 text-xs text-text-secondary">
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={groundTrackSettings.showGroundTrack}
                onChange={(e) =>
                  onGroundTrackSettingsChange({
                    ...groundTrackSettings,
                    showGroundTrack: e.target.checked,
                  })
                }
                className="accent-stellar"
              />
              {t("globe3d.orbital.groundTrack")}
            </label>
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={groundTrackSettings.show3DTrack}
                onChange={(e) =>
                  onGroundTrackSettingsChange({
                    ...groundTrackSettings,
                    show3DTrack: e.target.checked,
                  })
                }
                className="accent-stellar"
              />
              {t("globe3d.orbital.groundTrack3D")}
            </label>
          </div>

          <div>
            <label htmlFor="gt-duration" className="block text-xs text-text-secondary mb-1">
              {t("globe3d.orbital.groundTrackDuration")} ({groundTrackSettings.durationMinutes} {t("globe3d.orbital.groundTrackDurationUnit")})
            </label>
            <input
              id="gt-duration"
              type="range"
              min={30}
              max={240}
              step={30}
              value={groundTrackSettings.durationMinutes}
              onChange={(e) =>
                onGroundTrackSettingsChange({
                  ...groundTrackSettings,
                  durationMinutes: Number(e.target.value),
                })
              }
              className="w-full accent-stellar"
            />
          </div>

          <div>
            <label htmlFor="gt-step" className="block text-xs text-text-secondary mb-1">
              {t("globe3d.orbital.groundTrackStep")} ({groundTrackSettings.stepSeconds} {t("globe3d.orbital.groundTrackStepUnit")})
            </label>
            <input
              id="gt-step"
              type="range"
              min={10}
              max={300}
              step={10}
              value={groundTrackSettings.stepSeconds}
              onChange={(e) =>
                onGroundTrackSettingsChange({
                  ...groundTrackSettings,
                  stepSeconds: Number(e.target.value),
                })
              }
              className="w-full accent-stellar"
            />
          </div>
        </div>
      )}
    </Card>
  );
}
