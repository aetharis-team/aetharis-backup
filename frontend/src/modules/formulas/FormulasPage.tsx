import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Tabs } from "@/shared/components";
import ManageTab from "./tabs/ManageTab";
import PreviewTab from "./tabs/PreviewTab";
import VersionsTab from "./tabs/VersionsTab";

type TabId = "manage" | "preview" | "versions";

export default function FormulasPage() {
  const { t } = useTranslation("modules");
  const [activeTab, setActiveTab] = useState<TabId>("manage");

  const TABS: Array<{ id: TabId; label: string }> = [
    { id: "manage", label: t("formulas.tabs.manage", "Manage") },
    { id: "preview", label: t("formulas.tabs.preview", "Preview") },
    { id: "versions", label: t("formulas.tabs.versions", "Versions") },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-xl font-semibold text-text-primary">
          {t("formulas.title", "Formula Management")}
        </h2>
      </div>

      <Tabs
        tabs={TABS}
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as TabId)}
      />

      <div className="mt-4">
        {activeTab === "manage" && <ManageTab />}
        {activeTab === "preview" && <PreviewTab />}
        {activeTab === "versions" && <VersionsTab />}
      </div>
    </div>
  );
}
