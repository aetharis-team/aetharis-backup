import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import SiteSelector from "../components/SiteSelector";
import OrbitSelector from "../components/OrbitSelector";
import { useDataSources } from "../api";
import type { LaunchSite, TargetOrbit, RiskAssessmentRequest } from "../types";

interface ConfigTabProps {
  sites: LaunchSite[];
  orbits: TargetOrbit[];
  onAssess: (req: RiskAssessmentRequest) => void;
  isLoading: boolean;
}

export default function ConfigTab({ sites, orbits, onAssess, isLoading }: ConfigTabProps) {
  const { t } = useTranslation("modules");
  const [selectedSite, setSelectedSite] = useState("");
  const [selectedOrbit, setSelectedOrbit] = useState("");
  const [launchDatetime, setLaunchDatetime] = useState("");
  const [customAltitude, setCustomAltitude] = useState(400);
  const [customInclination, setCustomInclination] = useState(51.6);
  const { data: dataSources, isLoading: dsLoading } = useDataSources();

  const canAssess = selectedSite !== "" && selectedOrbit !== "";

  function handleCustomChange(altitude: number, inclination: number) {
    setCustomAltitude(altitude);
    setCustomInclination(inclination);
  }

  function handleAssess() {
    const req: RiskAssessmentRequest = {
      launch_site: selectedSite,
      target_orbit: selectedOrbit,
    };
    if (launchDatetime) {
      req.launch_datetime = new Date(launchDatetime).toISOString();
    }
    if (selectedOrbit === "custom") {
      req.custom_altitude_km = customAltitude;
      req.custom_inclination_deg = customInclination;
    }
    onAssess(req);
  }

  return (
    <div className="space-y-6">
      <SiteSelector sites={sites} value={selectedSite} onChange={setSelectedSite} />
      <OrbitSelector
        orbits={orbits}
        value={selectedOrbit}
        onChange={setSelectedOrbit}
        customAltitude={customAltitude}
        customInclination={customInclination}
        onCustomChange={handleCustomChange}
      />

      <div className="space-y-3">
        <label htmlFor="launch-datetime" className="block text-sm font-medium text-text-secondary">
          {t("launchRisk.config.launchDate")}
        </label>
        <input
          id="launch-datetime"
          type="datetime-local"
          value={launchDatetime}
          onChange={(e) => setLaunchDatetime(e.target.value)}
          className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
      </div>

      {!dsLoading && dataSources && (
        <div className="rounded-md border border-graphite bg-slate p-4">
          <h3 className="mb-3 text-sm font-medium text-text-secondary">
            {t("launchRisk.dataSources.title")}
          </h3>
          <div className="flex gap-4">
            <div className="flex items-center gap-2">
              <span
                className={`inline-block h-2 w-2 rounded-full ${dataSources.celestrak.available ? "bg-green-500" : "bg-red-500"}`}
              />
              <span className="text-sm text-text-primary">
                Celestrak
                {dataSources.celestrak.available && (
                  <span className="ml-1 text-text-tertiary">
                    ({dataSources.celestrak.categories} {t("launchRisk.dataSources.categories")})
                  </span>
                )}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`inline-block h-2 w-2 rounded-full ${dataSources.spacetrack.available ? "bg-green-500" : "bg-red-500"}`}
              />
              <span className="text-sm text-text-primary">
                Space-Track
                {!dataSources.spacetrack.available && (
                  <span className="ml-1 text-text-tertiary">
                    ({t("launchRisk.dataSources.notConfigured")})
                  </span>
                )}
              </span>
            </div>
          </div>
        </div>
      )}

      <Button onClick={handleAssess} disabled={!canAssess} isLoading={isLoading} size="lg">
        {t("launchRisk.config.assessRisk")}
      </Button>
    </div>
  );
}
