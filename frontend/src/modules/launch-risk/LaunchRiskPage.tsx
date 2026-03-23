import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { FormulaParameterPanel, LoadingSpinner, Tabs } from "@/shared/components";
import { useSites, useOrbits, useAssessRisk, useAssessmentDetail } from "./hooks";
import ConfigTab from "./tabs/ConfigTab";
import ResultsTab from "./tabs/ResultsTab";
import WindowsTab from "./tabs/WindowsTab";
import HistoryTab from "./tabs/HistoryTab";
import TLETab from "./tabs/TLETab";
import type { RiskAssessmentRequest, RiskAssessmentResponse } from "@/api/types";
import type { TabId } from "./types";

type ExtendedTabId = TabId | "history";

export default function LaunchRiskPage() {
  const { t } = useTranslation("modules");

  const TABS = [
    { id: "config" as const, label: t("launchRisk.tabs.config") },
    { id: "results" as const, label: t("launchRisk.tabs.results") },
    { id: "windows" as const, label: t("launchRisk.tabs.windows") },
    { id: "tle" as const, label: t("launchRisk.tabs.tle") },
    { id: "history" as const, label: t("launchRisk.tabs.history") },
    { id: "options" as const, label: t("launchRisk.tabs.options") },
  ];
  const [activeTab, setActiveTab] = useState<ExtendedTabId>("config");
  const [assessmentResult, setAssessmentResult] = useState<RiskAssessmentResponse | null>(null);
  const [selectedHistoryId, setSelectedHistoryId] = useState<string | null>(null);

  const sites = useSites();
  const orbits = useOrbits();
  const assessMutation = useAssessRisk();
  const historyDetail = useAssessmentDetail(selectedHistoryId);

  function handleAssess(req: RiskAssessmentRequest) {
    assessMutation.mutate(req, {
      onSuccess: (data) => {
        setAssessmentResult(data);
        setSelectedHistoryId(null);
        setActiveTab("results");
      },
      onError: () => toast.error(t("launchRisk.assess.error")),
    });
  }

  function handleLoadHistory(id: string) {
    setSelectedHistoryId(id);
    setActiveTab("results");
  }

  const displayResult = selectedHistoryId && historyDetail.data
    ? historyDetail.data
    : assessmentResult;

  useEffect(() => {
    if (sites.isError || orbits.isError) {
      toast.error(t("launchRisk.loadError"));
    }
  }, [sites.isError, orbits.isError, t]);

  const isLoading = sites.isLoading || orbits.isLoading;

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (sites.isError || orbits.isError) {
    return (
      <div className="space-y-6">
        <h2 className="font-display text-xl font-semibold text-text-primary">{t("launchRisk.title")}</h2>
        <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert">
          {t("launchRisk.loadError")}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">{t("launchRisk.title")}</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as ExtendedTabId)} />
      <div className="mt-4">
        {activeTab === "config" && (
          <ConfigTab
            sites={sites.data?.sites ?? []}
            orbits={orbits.data?.orbits ?? []}
            onAssess={handleAssess}
            isLoading={assessMutation.isPending}
          />
        )}
        {activeTab === "results" && <ResultsTab result={displayResult} />}
        {activeTab === "windows" && (
          <WindowsTab windows={displayResult?.optimal_windows ?? []} />
        )}
        {activeTab === "tle" && <TLETab />}
        {activeTab === "history" && <HistoryTab onLoad={handleLoadHistory} />}
        {activeTab === "options" && <FormulaParameterPanel module="launch_risk" />}
      </div>
    </div>
  );
}
