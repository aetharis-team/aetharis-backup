import { useState } from "react";
import { Tabs, LoadingSpinner } from "@/shared/components";
import { useSites, useOrbits, useAssessRisk } from "./api";
import ConfigTab from "./tabs/ConfigTab";
import ResultsTab from "./tabs/ResultsTab";
import WindowsTab from "./tabs/WindowsTab";
import type { TabId, RiskAssessmentRequest, RiskAssessmentResponse } from "./types";

const TABS = [
  { id: "config" as const, label: "Config" },
  { id: "results" as const, label: "Results" },
  { id: "windows" as const, label: "Windows" },
];

export default function LaunchRiskPage() {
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
      <h2 className="font-display text-xl font-semibold text-text-primary">Launch Risk</h2>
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
      </div>
    </div>
  );
}
