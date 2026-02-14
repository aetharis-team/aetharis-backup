import { Card } from "@/shared/components";
import type { LaunchSite } from "../types";

interface SiteSelectorProps {
  sites: LaunchSite[];
  value: string;
  onChange: (name: string) => void;
}

export default function SiteSelector({ sites, value, onChange }: SiteSelectorProps) {
  const selected = sites.find((s) => s.name === value);

  return (
    <div className="space-y-3">
      <label htmlFor="site-select" className="block text-sm font-medium text-text-secondary">
        Launch Site
      </label>
      <select
        id="site-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
      >
        <option value="">Select a launch site</option>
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
              <span>Operator: {selected.operator}</span>
              <span>
                Lat {selected.lat.toFixed(3)}, Lon {selected.lon.toFixed(3)}
              </span>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
