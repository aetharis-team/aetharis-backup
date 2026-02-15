import { useState } from "react";
import { useTranslation } from "react-i18next";
import { FormulaParameterPanel, Tabs } from "@/shared/components";
import ScanTab from "./tabs/ScanTab";
import POIsTab from "./tabs/POIsTab";
import RulesTab from "./tabs/RulesTab";
import StatsTab from "./tabs/StatsTab";
import type { TabId } from "./types";

export default function DiscoveryEnginePage() {
  const { t } = useTranslation("modules");
  const [activeTab, setActiveTab] = useState<TabId>("scan");

  const TABS = [
    { id: "scan" as const, label: t("discoveryEngine.tabs.scan") },
    { id: "pois" as const, label: t("discoveryEngine.tabs.pois") },
    { id: "rules" as const, label: t("discoveryEngine.tabs.rules") },
    { id: "stats" as const, label: t("discoveryEngine.tabs.stats") },
    { id: "options" as const, label: t("discoveryEngine.tabs.options") },
  ];

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">{t("discoveryEngine.title")}</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "scan" && <ScanTab />}
        {activeTab === "pois" && <POIsTab />}
        {activeTab === "rules" && <RulesTab />}
        {activeTab === "stats" && <StatsTab />}
        {activeTab === "options" && <FormulaParameterPanel module="discovery_engine" />}
      </div>
    </div>
  );
}
