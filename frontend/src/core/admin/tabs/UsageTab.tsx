import { useState } from "react";
import Select from "@/shared/components/Select";
import Table from "@/shared/components/Table";
import { useUsers, useUserUsage } from "../api";
import type { Column } from "@/shared/components/Table";

interface ModuleUsageRow {
  module: string;
  daily: number;
  monthly: number;
}

export default function UsageTab() {
  const [selectedUserId, setSelectedUserId] = useState("");
  const { data: usersData } = useUsers({ limit: 100 });
  const { data: usageData, isLoading } = useUserUsage(selectedUserId);

  const userOptions = (usersData?.users ?? []).map((u) => ({
    value: u.id,
    label: u.email,
  }));

  const rows: ModuleUsageRow[] = usageData
    ? Object.entries(usageData.modules).map(([module, usage]) => ({
        module,
        daily: usage.daily ?? 0,
        monthly: usage.monthly ?? 0,
      }))
    : [];

  const columns: Column<ModuleUsageRow>[] = [
    { key: "module", header: "Module" },
    { key: "daily", header: "Daily" },
    { key: "monthly", header: "Monthly" },
  ];

  return (
    <div className="space-y-4">
      <Select
        options={userOptions}
        value={selectedUserId}
        onChange={setSelectedUserId}
        placeholder="Select a user"
      />
      {isLoading && selectedUserId && (
        <span className="text-sm text-text-tertiary">Loading usage...</span>
      )}
      {selectedUserId && (
        <Table
          columns={columns}
          data={rows}
          keyExtractor={(r) => r.module}
          emptyMessage="No usage data"
        />
      )}
    </div>
  );
}
