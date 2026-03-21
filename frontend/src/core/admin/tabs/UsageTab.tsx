import { useState } from "react";
import { useTranslation } from "react-i18next";
import Select from "@/shared/components/Select";
import Table from "@/shared/components/Table";
import { useUsers, useUserUsage } from "../hooks";
import type { Column } from "@/shared/components/Table";

interface ModuleUsageRow {
  module: string;
  daily: number;
  monthly: number;
}

export default function UsageTab() {
  const { t } = useTranslation("admin");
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
    { key: "module", header: t("usage.module") },
    { key: "daily", header: t("usage.daily") },
    { key: "monthly", header: t("usage.monthly") },
  ];

  return (
    <div className="space-y-4">
      <Select
        options={userOptions}
        value={selectedUserId}
        onChange={setSelectedUserId}
        placeholder={t("usage.selectUser")}
      />
      {isLoading && selectedUserId && (
        <span className="text-sm text-text-tertiary">{t("usage.loading")}</span>
      )}
      {selectedUserId && (
        <Table
          columns={columns}
          data={rows}
          keyExtractor={(r) => r.module}
          emptyMessage={t("usage.noData")}
        />
      )}
    </div>
  );
}
