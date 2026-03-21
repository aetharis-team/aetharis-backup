import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Card } from "@/shared/components";
import type { TargetOrbit } from "@/api/types";

interface OrbitSelectorProps {
  orbits: TargetOrbit[];
  value: string;
  onChange: (name: string) => void;
  customAltitude?: number;
  customInclination?: number;
  onCustomChange?: (altitude: number, inclination: number) => void;
}

export default function OrbitSelector({
  orbits,
  value,
  onChange,
  customAltitude,
  customInclination,
  onCustomChange,
}: OrbitSelectorProps) {
  const { t } = useTranslation("modules");
  const [isCustom, setIsCustom] = useState(value === "custom");
  const selected = orbits.find((o) => o.name === value);

  function handleToggleCustom() {
    const next = !isCustom;
    setIsCustom(next);
    if (next) {
      onChange("custom");
      onCustomChange?.(customAltitude ?? 400, customInclination ?? 51.6);
    } else {
      onChange("");
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <label htmlFor="orbit-select" className="block text-sm font-medium text-text-secondary">
          {t("launchRisk.config.targetOrbit")}
        </label>
        <button
          type="button"
          onClick={handleToggleCustom}
          className="text-xs text-stellar hover:text-stellar/80"
        >
          {isCustom ? t("launchRisk.config.presetOrbit") : t("launchRisk.config.customOrbit")}
        </button>
      </div>

      {isCustom ? (
        <Card>
          <div className="space-y-4">
            <div>
              <label htmlFor="custom-altitude" className="block text-xs font-medium text-text-secondary mb-1">
                {t("launchRisk.config.altitude")} (200-36000 km)
              </label>
              <input
                id="custom-altitude"
                type="number"
                min={200}
                max={36000}
                step={10}
                value={customAltitude ?? 400}
                onChange={(e) => onCustomChange?.(Number(e.target.value), customInclination ?? 51.6)}
                className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="custom-inclination" className="block text-xs font-medium text-text-secondary mb-1">
                {t("launchRisk.config.inclination")} (0-180 deg)
              </label>
              <input
                id="custom-inclination"
                type="number"
                min={0}
                max={180}
                step={0.1}
                value={customInclination ?? 51.6}
                onChange={(e) => onCustomChange?.(customAltitude ?? 400, Number(e.target.value))}
                className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
              />
            </div>
          </div>
        </Card>
      ) : (
        <>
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
        </>
      )}
    </div>
  );
}
