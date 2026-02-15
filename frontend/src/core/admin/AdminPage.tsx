import { useState } from "react";
import Tabs from "@/shared/components/Tabs";
import UsersTab from "./tabs/UsersTab";
import PipelineTab from "./tabs/PipelineTab";
import UsageTab from "./tabs/UsageTab";

const TABS = [
  { id: "users", label: "Users" },
  { id: "pipeline", label: "Pipeline" },
  { id: "usage", label: "Usage" },
];

export default function AdminPage() {
  const [activeTab, setActiveTab] = useState("users");

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">
        Administration
      </h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={setActiveTab} />
      <div className="mt-4">
        {activeTab === "users" && <UsersTab />}
        {activeTab === "pipeline" && <PipelineTab />}
        {activeTab === "usage" && <UsageTab />}
      </div>
    </div>
  );
}
