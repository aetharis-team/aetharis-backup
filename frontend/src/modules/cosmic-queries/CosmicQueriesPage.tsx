import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { FormulaParameterPanel, Tabs } from "@/shared/components";
import SearchTab from "./tabs/SearchTab";
import ExploreTab from "./tabs/ExploreTab";
import AnomaliesTab from "./tabs/AnomaliesTab";
import HistoryTab from "./tabs/HistoryTab";
import DiagramTab from "./tabs/DiagramTab";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { TabId } from "./types";

export default function CosmicQueriesPage() {
  const { t } = useTranslation("modules");

  const TABS = [
    { id: "search" as const, label: t("cosmicQueries.tabs.search") },
    { id: "explore" as const, label: t("cosmicQueries.tabs.explore") },
    { id: "anomalies" as const, label: t("cosmicQueries.tabs.anomalies") },
    { id: "history" as const, label: t("cosmicQueries.tabs.history") },
    { id: "diagrams" as const, label: t("cosmicQueries.tabs.diagrams") },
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
    setActiveTab("explore");
  }, []);

  const handleCrossmatchResults = useCallback((response: QueryResponse) => {
    setCrossmatchResults(response);
    setActiveTab("explore");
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
        {activeTab === "explore" && (
          <ExploreTab searchResults={searchResults} crossmatchResults={crossmatchResults} anomalyResult={anomalyResult} onDetectAnomalies={handleDetectAnomalies} />
        )}
        {activeTab === "anomalies" && <AnomaliesTab data={anomalyData} onAnomalyResult={setAnomalyResult} />}
        {activeTab === "history" && <HistoryTab onLoadQuery={handleLoadQuery} />}
        {activeTab === "diagrams" && (
          <DiagramTab searchResults={searchResults} crossmatchResults={crossmatchResults} anomalyResult={anomalyResult} />
        )}
        {activeTab === "options" && <FormulaParameterPanel module="cosmic_queries" />}
      </div>
    </div>
  );
}
