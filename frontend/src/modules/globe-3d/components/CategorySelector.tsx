import { useTranslation } from "react-i18next";

interface CategorySelectorProps {
  value: string;
  onChange: (category: string) => void;
}

export default function CategorySelector({ value, onChange }: CategorySelectorProps) {
  const { t } = useTranslation("modules");

  const categories = [
    { value: "stations", label: t("globe3d.globe.spaceStations") },
    { value: "active", label: t("globe3d.globe.activeSatellites") },
    { value: "starlink", label: t("globe3d.globe.starlink") },
    { value: "oneweb", label: t("globe3d.globe.oneweb") },
    { value: "visual", label: t("globe3d.globe.visibleSatellites") },
    { value: "weather", label: t("globe3d.globe.weatherSatellites") },
    { value: "noaa", label: t("globe3d.globe.noaa") },
    { value: "gps-ops", label: t("globe3d.globe.gpsOperational") },
    { value: "galileo", label: t("globe3d.globe.galileo") },
    { value: "debris", label: t("globe3d.globe.debrisCosmos") },
  ];

  return (
    <div>
      <label htmlFor="category-select" className="block text-sm font-medium text-text-secondary mb-1">
        {t("globe3d.globe.category")}
      </label>
      <select
        id="category-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
      >
        {categories.map((cat) => (
          <option key={cat.value} value={cat.value}>
            {cat.label}
          </option>
        ))}
      </select>
    </div>
  );
}
