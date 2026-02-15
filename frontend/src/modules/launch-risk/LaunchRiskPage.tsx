import { useState } from "react";
import { useTranslation } from "react-i18next";
import { FormulaParameterPanel, LoadingSpinner, Tabs } from "@/shared/components";
import { useSites, useOrbits, useAssessRisk } from "./api";
import ConfigTab from "./tabs/ConfigTab";
import ResultsTab from "./tabs/ResultsTab";
import WindowsTab from "./tabs/WindowsTab";
import type { TabId, RiskAssessmentRequest, RiskAssessmentResponse } from "./types";

export default function LaunchRiskPage() {
  const { t } = useTranslation("modules");

  const TABS = [
    { id: "config" as const, label: t("launchRisk.tabs.config") },
    { id: "results" as const, label: t("launchRisk.tabs.results") },
    { id: "windows" as const, label: t("launchRisk.tabs.windows") },
    { id: "options" as const, label: t("launchRisk.tabs.options") },
  ];
  const [activeTab, setActiveTab] = useState<TabId>("config");
  const [assessmentResult, setAssessmentResult] = useState<RiskAssessmentResponse | null>(null);

  const sites = useSites();
  const orbits = useOrbits();
  const assessMutation = useAssessRisk();

  function handleAssess(req: RiskAssessmentRequest) {
    assessMutation.mutate(req, {
      onSuccess: (data) => {
        setAssessmentResult(data);
        setActiveTab("results");
      },
    });
  }

  const isLoading = sites.isLoading || orbits.isLoading;

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">{t("launchRisk.title")}</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "config" && (
          <ConfigTab
            sites={sites.data?.sites ?? []}
            orbits={orbits.data?.orbits ?? []}
            onAssess={handleAssess}
            isLoading={assessMutation.isPending}
          />
        )}
        {activeTab === "results" && <ResultsTab result={assessmentResult} />}
        {activeTab === "windows" && (
          <WindowsTab windows={assessmentResult?.optimal_windows ?? []} />
        )}
        {activeTab === "options" && <FormulaParameterPanel module="launch_risk" />}
      </div>
    </div>
  );
}
