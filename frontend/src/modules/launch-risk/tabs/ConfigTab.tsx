import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import SiteSelector from "../components/SiteSelector";
import OrbitSelector from "../components/OrbitSelector";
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

  const canAssess = selectedSite !== "" && selectedOrbit !== "";

  function handleAssess() {
    const req: RiskAssessmentRequest = {
      launch_site: selectedSite,
      target_orbit: selectedOrbit,
    };
    if (launchDatetime) {
      req.launch_datetime = new Date(launchDatetime).toISOString();
    }
    onAssess(req);
  }

  return (
    <div className="space-y-6">
      <SiteSelector sites={sites} value={selectedSite} onChange={setSelectedSite} />
      <OrbitSelector orbits={orbits} value={selectedOrbit} onChange={setSelectedOrbit} />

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

      <Button onClick={handleAssess} disabled={!canAssess} isLoading={isLoading} size="lg">
        {t("launchRisk.config.assessRisk")}
      </Button>
    </div>
  );
}
