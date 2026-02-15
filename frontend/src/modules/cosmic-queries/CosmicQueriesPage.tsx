import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { FormulaParameterPanel, Tabs } from "@/shared/components";
import SearchTab from "./tabs/SearchTab";
import ResultsTab from "./tabs/ResultsTab";
import AnomaliesTab from "./tabs/AnomaliesTab";
import HistoryTab from "./tabs/HistoryTab";
import type { TabId, QueryResponse, AnomalyResponse } from "./types";

export default function CosmicQueriesPage() {
  const { t } = useTranslation("modules");

  const TABS = [
    { id: "search" as const, label: t("cosmicQueries.tabs.search") },
    { id: "results" as const, label: t("cosmicQueries.tabs.results") },
    { id: "anomalies" as const, label: t("cosmicQueries.tabs.anomalies") },
    { id: "history" as const, label: t("cosmicQueries.tabs.history") },
    { id: "options" as const, label: t("cosmicQueries.tabs.options") },
  ];
  const [activeTab, setActiveTab] = useState<TabId>("search");
  const [queryResults, setQueryResults] = useState<QueryResponse | null>(null);
  const [anomalyData, setAnomalyData] = useState<Record<string, unknown>[]>([]);
  const [anomalyResult, setAnomalyResult] = useState<AnomalyResponse | null>(null);

  const handleResults = useCallback((response: QueryResponse) => {
    setQueryResults(response);
    setActiveTab("results");
  }, []);

  const handleDetectAnomalies = useCallback((data: Record<string, unknown>[]) => {
    setAnomalyData(data);
    setActiveTab("anomalies");
  }, []);

  const handleLoadQuery = useCallback((_params: Record<string, unknown>) => {
    // Pre-fill search tab and switch to it
    setActiveTab("search");
  }, []);

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">{t("cosmicQueries.title")}</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "search" && <SearchTab onResults={handleResults} />}
        {activeTab === "results" && (
          <ResultsTab queryResults={queryResults} anomalyResult={anomalyResult} onDetectAnomalies={handleDetectAnomalies} />
        )}
        {activeTab === "anomalies" && <AnomaliesTab data={anomalyData} onAnomalyResult={setAnomalyResult} />}
        {activeTab === "history" && <HistoryTab onLoadQuery={handleLoadQuery} />}
        {activeTab === "options" && <FormulaParameterPanel module="cosmic_queries" />}
      </div>
    </div>
  );
}
