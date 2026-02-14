import { useState, useCallback } from "react";
import { Tabs } from "@/shared/components";
import SearchTab from "./tabs/SearchTab";
import ResultsTab from "./tabs/ResultsTab";
import AnomaliesTab from "./tabs/AnomaliesTab";
import HistoryTab from "./tabs/HistoryTab";
import type { TabId, QueryResponse } from "./types";

const TABS = [
  { id: "search" as const, label: "Search" },
  { id: "results" as const, label: "Results" },
  { id: "anomalies" as const, label: "Anomalies" },
  { id: "history" as const, label: "History" },
];

export default function CosmicQueriesPage() {
  const [activeTab, setActiveTab] = useState<TabId>("search");
  const [queryResults, setQueryResults] = useState<QueryResponse | null>(null);
  const [anomalyData, setAnomalyData] = useState<Record<string, unknown>[]>([]);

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
      <h2 className="font-display text-xl font-semibold text-text-primary">Cosmic Queries</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "search" && <SearchTab onResults={handleResults} />}
        {activeTab === "results" && (
          <ResultsTab queryResults={queryResults} onDetectAnomalies={handleDetectAnomalies} />
        )}
        {activeTab === "anomalies" && <AnomaliesTab data={anomalyData} />}
        {activeTab === "history" && <HistoryTab onLoadQuery={handleLoadQuery} />}
      </div>
    </div>
  );
}
