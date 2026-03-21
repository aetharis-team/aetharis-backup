import { useTranslation } from "react-i18next";
import { Badge } from "@/shared/components";
import type { HighRiskObject } from "@/api/types";

interface HighRiskObjectsTableProps {
  objects: HighRiskObject[];
}

const levelVariant: Record<string, "danger" | "warning" | "info"> = {
  critical: "danger",
  high: "warning",
  moderate: "info",
};

export default function HighRiskObjectsTable({ objects }: HighRiskObjectsTableProps) {
  const { t } = useTranslation("modules");

  if (objects.length === 0) {
    return (
      <div className="rounded-lg border border-graphite bg-obsidian p-6 text-center text-sm text-text-tertiary">
        {t("launchRisk.results.noHighRisk")}
      </div>
    );
  }

  const sorted = [...objects].sort((a, b) => a.distance_km - b.distance_km);

  return (
    <div className="overflow-x-auto rounded-lg border border-graphite">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate text-xs text-text-secondary">
          <tr>
            <th className="px-4 py-2">{t("launchRisk.results.noradId")}</th>
            <th className="px-4 py-2">{t("launchRisk.results.name")}</th>
            <th className="px-4 py-2">{t("launchRisk.results.distanceKm")}</th>
            <th className="px-4 py-2">{t("launchRisk.results.riskLevel")}</th>
            <th className="px-4 py-2">{t("launchRisk.results.type")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-graphite bg-obsidian">
          {sorted.map((obj) => (
            <tr key={obj.norad_id}>
              <td className="whitespace-nowrap px-4 py-2 font-data text-text-primary">
                {obj.norad_id}
              </td>
              <td className="px-4 py-2 text-text-primary">{obj.name}</td>
              <td className="whitespace-nowrap px-4 py-2 font-data text-text-primary">
                {obj.distance_km.toFixed(1)}
              </td>
              <td className="px-4 py-2">
                <Badge variant={levelVariant[obj.risk_level] ?? "info"} size="sm">
                  {t(`launchRisk.objectLevels.${obj.risk_level}`)}
                </Badge>
              </td>
              <td className="px-4 py-2 text-text-tertiary">{obj.object_type ?? "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
