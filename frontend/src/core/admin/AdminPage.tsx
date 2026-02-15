import { useState } from "react";
import { useTranslation } from "react-i18next";
import Tabs from "@/shared/components/Tabs";
import UsersTab from "./tabs/UsersTab";
import PipelineTab from "./tabs/PipelineTab";
import UsageTab from "./tabs/UsageTab";
import FormulasTab from "./tabs/FormulasTab";

export default function AdminPage() {
  const { t } = useTranslation("admin");
  const [activeTab, setActiveTab] = useState("users");

  const TABS = [
    { id: "users", label: t("tabs.users") },
    { id: "pipeline", label: t("tabs.pipeline") },
    { id: "usage", label: t("tabs.usage") },
    { id: "formulas", label: t("tabs.formulas") },
  ];

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">
        {t("title")}
      </h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={setActiveTab} />
      <div className="mt-4">
        {activeTab === "users" && <UsersTab />}
        {activeTab === "pipeline" && <PipelineTab />}
        {activeTab === "usage" && <UsageTab />}
        {activeTab === "formulas" && <FormulasTab />}
      </div>
    </div>
  );
}
