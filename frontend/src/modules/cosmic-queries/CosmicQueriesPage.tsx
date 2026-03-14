import { useState, useCallback, lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { FormulaParameterPanel, LoadingSpinner, Tabs } from "@/shared/components";
import SearchTab from "./tabs/SearchTab";
import ResultsTab from "./tabs/ResultsTab";
import AnomaliesTab from "./tabs/AnomaliesTab";
import HistoryTab from "./tabs/HistoryTab";
import type { TabId, QueryResponse, AnomalyResponse } from "./types";

const DiagramTab = lazy(() => import("./tabs/DiagramTab"));

export default function CosmicQueriesPage() {
  const { t } = useTranslation("modules");

  const TABS = [
    { id: "search" as const, label: t("cosmicQueries.tabs.search") },
    { id: "results" as const, label: t("cosmicQueries.tabs.results") },
    { id: "anomalies" as const, label: t("cosmicQueries.tabs.anomalies") },
    { id: "history" as const, label: t("cosmicQueries.tabs.history") },
    { id: "diagram" as const, label: t("cosmicQueries.tabs.diagram") },
    { id: "options" as const, label: t("cosmicQueries.tabs.options") },
  ];
  const [activeTab, setActiveTab] = useState<TabId>("search");
  const [searchResults, setSearchResults] = useState<QueryResponse | null>(null);
  const [crossmatchResults, setCrossmatchResults] = useState<QueryResponse | null>(null);
  const [anomalyData, setAnomalyData] = useState<Record<string, unknown>[]>([]);
  const [anomalyResult, setAnomalyResult] = useState<AnomalyResponse | null>(null);
  const [loadedParams, setLoadedParams] = useState<Record<string, unknown> | null>(null);

  const handleSearchResults = useCallback((response: QueryResponse) => {
    setSearchResults(response);
    setActiveTab("results");
  }, []);

  const handleCrossmatchResults = useCallback((response: QueryResponse) => {
    setCrossmatchResults(response);
    setActiveTab("results");
  }, []);

  const handleDetectAnomalies = useCallback((data: Record<string, unknown>[]) => {
    setAnomalyData(data);
    setActiveTab("anomalies");
  }, []);

  const handleLoadQuery = useCallback((params: Record<string, unknown>) => {
    setLoadedParams(params);
    setActiveTab("search");
  }, []);

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">{t("cosmicQueries.title")}</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "search" && <SearchTab onSearchResults={handleSearchResults} onCrossmatchResults={handleCrossmatchResults} loadedParams={loadedParams} onParamsConsumed={() => setLoadedParams(null)} />}
        {activeTab === "results" && (
          <ResultsTab searchResults={searchResults} crossmatchResults={crossmatchResults} anomalyResult={anomalyResult} onDetectAnomalies={handleDetectAnomalies} />
        )}
        {activeTab === "anomalies" && <AnomaliesTab data={anomalyData} onAnomalyResult={setAnomalyResult} />}
        {activeTab === "history" && <HistoryTab onLoadQuery={handleLoadQuery} />}
        {activeTab === "diagram" && (
          <Suspense fallback={<LoadingSpinner />}>
            <DiagramTab searchResults={searchResults} crossmatchResults={crossmatchResults} anomalyResult={anomalyResult} />
          </Suspense>
        )}
        {activeTab === "options" && <FormulaParameterPanel module="cosmic_queries" />}
      </div>
    </div>
  );
}
