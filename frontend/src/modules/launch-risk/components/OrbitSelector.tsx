import { useTranslation } from "react-i18next";
import { Card } from "@/shared/components";
import type { TargetOrbit } from "../types";

interface OrbitSelectorProps {
  orbits: TargetOrbit[];
  value: string;
  onChange: (name: string) => void;
}

export default function OrbitSelector({ orbits, value, onChange }: OrbitSelectorProps) {
  const { t } = useTranslation("modules");
  const selected = orbits.find((o) => o.name === value);

  return (
    <div className="space-y-3">
      <label htmlFor="orbit-select" className="block text-sm font-medium text-text-secondary">
        {t("launchRisk.config.targetOrbit")}
      </label>
      <select
        id="orbit-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
      >
        <option value="">{t("launchRisk.config.selectOrbit")}</option>
        {orbits.map((orbit) => (
          <option key={orbit.name} value={orbit.name}>
            {orbit.name}
          </option>
        ))}
      </select>

      {selected && (
        <Card>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-text-primary">{selected.name}</span>
              <span className="text-xs text-text-tertiary">
                {selected.alt_min}-{selected.alt_max} km
              </span>
            </div>
            <p className="text-xs text-text-secondary">{selected.description}</p>
            <div className="flex items-center gap-4 text-xs text-text-tertiary">
              <span>{t("launchRisk.config.inclination")} {selected.typical_inc} deg</span>
            </div>
            <div className="flex flex-wrap gap-1">
              {selected.use_cases.map((uc) => (
                <span
                  key={uc}
                  className="inline-flex rounded-full bg-signal/10 px-2 py-0.5 text-xs text-signal"
                >
                  {uc}
                </span>
              ))}
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
