import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Card, Button } from "@/shared/components";
import { useCheckVisibility } from "../hooks";
import type { VisibilityResponse } from "@/api/types";

type DataSource = "celestrak" | "spacetrack" | "combined";

interface VisibilityPanelProps {
  noradId: number | null;
}

export default function VisibilityPanel({ noradId }: VisibilityPanelProps) {
  const { t } = useTranslation("modules");
  const [observerLat, setObserverLat] = useState("");
  const [observerLon, setObserverLon] = useState("");
  const [observerAlt, setObserverAlt] = useState("0");
  const [source, setSource] = useState<DataSource>("celestrak");
  const [result, setResult] = useState<VisibilityResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const checkVisibility = useCheckVisibility();

  if (noradId === null) return null;

  function handleCompute() {
    const lat = parseFloat(observerLat);
    const lon = parseFloat(observerLon);
    const alt = parseFloat(observerAlt) || 0;

    if (isNaN(lat) || lat < -90 || lat > 90) {
      setError(t("globe3d.visibility.invalidLat"));
      return;
    }
    if (isNaN(lon) || lon < -180 || lon > 180) {
      setError(t("globe3d.visibility.invalidLon"));
      return;
    }

    setError(null);
    setResult(null);
    checkVisibility.mutate(
      {
        noradId: noradId!,
        observer_lat: lat,
        observer_lon: lon,
        observer_alt: alt,
        source,
      },
      {
        onSuccess: (data) => setResult(data),
        onError: () => setError(t("globe3d.visibility.computeError")),
      },
    );
  }

  return (
    <Card>
      <h4 className="text-sm font-semibold text-text-primary mb-3">
        {t("globe3d.visibility.title")} {noradId}
      </h4>

      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label htmlFor="vis-lat" className="block text-xs text-text-secondary mb-1">
              {t("globe3d.visibility.lat")}
            </label>
            <input
              id="vis-lat"
              type="number"
              min={-90}
              max={90}
              step="any"
              value={observerLat}
              onChange={(e) => setObserverLat(e.target.value)}
              placeholder="-90..90"
              className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="vis-lon" className="block text-xs text-text-secondary mb-1">
              {t("globe3d.visibility.lon")}
            </label>
            <input
              id="vis-lon"
              type="number"
              min={-180}
              max={180}
              step="any"
              value={observerLon}
              onChange={(e) => setObserverLon(e.target.value)}
              placeholder="-180..180"
              className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label htmlFor="vis-alt" className="block text-xs text-text-secondary mb-1">
            {t("globe3d.visibility.alt")}
          </label>
          <input
            id="vis-alt"
            type="number"
            min={0}
            step="any"
            value={observerAlt}
            onChange={(e) => setObserverAlt(e.target.value)}
            placeholder="0"
            className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="vis-source" className="block text-xs text-text-secondary mb-1">
            {t("globe3d.visibility.source")}
          </label>
          <select
            id="vis-source"
            value={source}
            onChange={(e) => setSource(e.target.value as DataSource)}
            className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
          >
            <option value="celestrak">{t("globe3d.visibility.sourceCelestrak")}</option>
            <option value="spacetrack">{t("globe3d.visibility.sourceSpacetrack")}</option>
            <option value="combined">{t("globe3d.visibility.sourceCombined")}</option>
          </select>
        </div>

        <Button
          size="sm"
          onClick={handleCompute}
          isLoading={checkVisibility.isPending}
          className="w-full"
        >
          {t("globe3d.visibility.compute")}
        </Button>
      </div>

      {error && (
        <div className="mt-2 rounded-md bg-flare/10 border border-flare/30 px-3 py-2">
          <p className="text-xs text-flare">{error}</p>
        </div>
      )}

      {result && (
        <div className="mt-3 pt-3 border-t border-graphite">
          <div className="flex items-center gap-2 mb-3">
            <span
              className={`inline-block h-2.5 w-2.5 rounded-full ${
                result.is_visible
                  ? "bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.5)]"
                  : "bg-flare shadow-[0_0_6px_rgba(239,68,68,0.4)]"
              }`}
            />
            <span className="text-sm font-medium text-text-primary">
              {result.is_visible
                ? t("globe3d.visibility.visible")
                : t("globe3d.visibility.notVisible")}
            </span>
          </div>

          <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
            <dt className="text-text-secondary">{t("globe3d.visibility.altitude")}</dt>
            <dd className="text-text-primary">{result.altitude_deg.toFixed(2)}&deg;</dd>

            <dt className="text-text-secondary">{t("globe3d.visibility.azimuth")}</dt>
            <dd className="text-text-primary">{result.azimuth_deg.toFixed(2)}&deg;</dd>

            <dt className="text-text-secondary">{t("globe3d.visibility.distance")}</dt>
            <dd className="text-text-primary">{result.distance_km.toFixed(1)} km</dd>
          </dl>
        </div>
      )}
    </Card>
  );
}
