import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { FormulaParameterPanel, Tabs } from "@/shared/components";
import SearchTab from "./tabs/SearchTab";
import ExploreTab from "./tabs/ExploreTab";
import AnomaliesTab from "./tabs/AnomaliesTab";
import HistoryTab from "./tabs/HistoryTab";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { CatalogRow, TabId, ExportQueryContext } from "./types";

export default function CosmicQueriesPage() {
  const { t } = useTranslation("modules");

  const TABS = [
    { id: "search" as const, label: t("cosmicQueries.tabs.search") },
    { id: "explore" as const, label: t("cosmicQueries.tabs.explore") },
    { id: "anomalies" as const, label: t("cosmicQueries.tabs.anomalies") },
    { id: "history" as const, label: t("cosmicQueries.tabs.history") },
    { id: "options" as const, label: t("cosmicQueries.tabs.options") },
  ];
  const [activeTab, setActiveTab] = useState<TabId>("search");
  const [searchResults, setSearchResults] = useState<QueryResponse | null>(null);
  const [crossmatchResults, setCrossmatchResults] = useState<QueryResponse | null>(null);
  const [anomalyData, setAnomalyData] = useState<CatalogRow[]>([]);
  const [anomalyResult, setAnomalyResult] = useState<AnomalyResponse | null>(null);
  const [loadedParams, setLoadedParams] = useState<Record<string, unknown> | null>(null);
  const [exportContext, setExportContext] = useState<ExportQueryContext | null>(null);

  const handleSearchResults = useCallback((response: QueryResponse, params?: { ra: number; dec: number; radius: number }) => {
    setSearchResults(response);
    if (response.catalog && params) {
      setExportContext({ catalog_name: response.catalog, ...params });
    }
    setActiveTab("explore");
  }, []);

  const handleCrossmatchResults = useCallback((response: QueryResponse) => {
    setCrossmatchResults(response);
    setActiveTab("explore");
  }, []);

  const handleDetectAnomalies = useCallback((data: CatalogRow[]) => {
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
          <ExploreTab searchResults={searchResults} crossmatchResults={crossmatchResults} anomalyResult={anomalyResult} onDetectAnomalies={handleDetectAnomalies} exportContext={exportContext} />
        )}
        {activeTab === "anomalies" && <AnomaliesTab data={anomalyData} onAnomalyResult={setAnomalyResult} />}
        {activeTab === "history" && <HistoryTab onLoadQuery={handleLoadQuery} />}
        {activeTab === "options" && <FormulaParameterPanel module="cosmic_queries" />}
      </div>
    </div>
  );
}
