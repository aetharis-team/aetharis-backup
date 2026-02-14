import { useState } from "react";
import { Tabs } from "@/shared/components";
import ScanTab from "./tabs/ScanTab";
import POIsTab from "./tabs/POIsTab";
import RulesTab from "./tabs/RulesTab";
import StatsTab from "./tabs/StatsTab";
import type { TabId } from "./types";

const TABS = [
  { id: "scan" as const, label: "Scan" },
  { id: "pois" as const, label: "POIs" },
  { id: "rules" as const, label: "Rules" },
  { id: "stats" as const, label: "Stats" },
];

export default function DiscoveryEnginePage() {
  const [activeTab, setActiveTab] = useState<TabId>("scan");

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">Discovery Engine</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "scan" && <ScanTab />}
        {activeTab === "pois" && <POIsTab />}
        {activeTab === "rules" && <RulesTab />}
        {activeTab === "stats" && <StatsTab />}
      </div>
    </div>
  );
}
