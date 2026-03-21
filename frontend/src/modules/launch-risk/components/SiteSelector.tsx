import { useTranslation } from "react-i18next";
import { Card } from "@/shared/components";
import type { LaunchSite } from "@/api/types";

interface SiteSelectorProps {
  sites: LaunchSite[];
  value: string;
  onChange: (name: string) => void;
}

export default function SiteSelector({ sites, value, onChange }: SiteSelectorProps) {
  const { t } = useTranslation("modules");
  const selected = sites.find((s) => s.name === value);

  return (
    <div className="space-y-3">
      <label htmlFor="site-select" className="block text-sm font-medium text-text-secondary">
        {t("launchRisk.config.launchSite")}
      </label>
      <select
        id="site-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
      >
        <option value="">{t("launchRisk.config.selectSite")}</option>
        {sites.map((site) => (
          <option key={site.name} value={site.name}>
            {site.name}
          </option>
        ))}
      </select>

      {selected && (
        <Card>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-text-primary">{selected.name}</span>
              <span className="text-xs text-text-tertiary">{selected.country}</span>
            </div>
            <p className="text-xs text-text-secondary">{selected.description}</p>
            <div className="flex gap-4 text-xs text-text-tertiary">
              <span>{t("launchRisk.config.operator")} {selected.operator}</span>
              <span>
                {t("launchRisk.config.lat")} {selected.lat.toFixed(3)}, {t("launchRisk.config.lon")} {selected.lon.toFixed(3)}
              </span>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
