import { useTranslation } from "react-i18next";

interface DisplayOptionsBarProps {
  showOrbits: boolean;
  showLabels: boolean;
  onToggleOrbits: (checked: boolean) => void;
  onToggleLabels: (checked: boolean) => void;
  onResetView: () => void;
}

export default function DisplayOptionsBar({
  showOrbits,
  showLabels,
  onToggleOrbits,
  onToggleLabels,
  onResetView,
}: DisplayOptionsBarProps) {
  const { t } = useTranslation("modules");

  return (
    <div className="flex items-center gap-3 text-xs text-text-secondary">
      <label className="flex items-center gap-1.5 cursor-pointer">
        <input type="checkbox" checked={showOrbits} onChange={(e) => onToggleOrbits(e.target.checked)} className="accent-stellar" />
        {t("globe3d.globe.showOrbits")}
      </label>
      <label className="flex items-center gap-1.5 cursor-pointer">
        <input type="checkbox" checked={showLabels} onChange={(e) => onToggleLabels(e.target.checked)} className="accent-stellar" />
        {t("globe3d.globe.showLabels")}
      </label>
      <button onClick={onResetView} className="ml-auto text-stellar hover:text-stellar/80 text-xs">
        {t("globe3d.globe.resetView")}
      </button>
    </div>
  );
}
