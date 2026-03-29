import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import CategorySelector from "./CategorySelector";
import { QUICK_FILTERS } from "../tabs/hooks";
import type { AltitudePreset, ObjectType, DataSource } from "../tabs/hooks";

interface FilterPanelProps {
  category: string;
  setCategory: (cat: string) => void;
  maxObjects: number;
  setMaxObjects: (n: number) => void;
  altitudePreset: AltitudePreset;
  setAltitudePreset: (p: AltitudePreset) => void;
  objectType: ObjectType;
  setObjectType: (t: ObjectType) => void;
  dataSource: DataSource;
  setDataSource: (s: DataSource) => void;
  searchQuery: string;
  setSearchQuery: (q: string) => void;
  activeQuickFilter: string | null;
  handleQuickFilter: (cat: string) => void;
  handleSearch: () => void;
  handleLoadCategory: () => void;
  handleLoadTracked: () => void;
  isGenerating: boolean;
  isLoadingTracked: boolean;
}

export default function FilterPanel({
  category,
  setCategory,
  maxObjects,
  setMaxObjects,
  altitudePreset,
  setAltitudePreset,
  objectType,
  setObjectType,
  dataSource,
  setDataSource,
  searchQuery,
  setSearchQuery,
  activeQuickFilter,
  handleQuickFilter,
  handleSearch,
  handleLoadCategory,
  handleLoadTracked,
  isGenerating,
  isLoadingTracked,
}: FilterPanelProps) {
  const { t } = useTranslation("modules");

  return (
    <>
      {/* Quick filters */}
      <div className="flex gap-1 flex-wrap">
        {QUICK_FILTERS.map((qf) => (
          <button
            key={qf.category}
            onClick={() => handleQuickFilter(qf.category)}
            disabled={isGenerating}
            className={`px-2 py-1 text-xs rounded-md border transition-colors ${
              activeQuickFilter === qf.category
                ? "border-stellar bg-stellar/10 text-stellar"
                : "border-graphite text-text-secondary hover:border-text-secondary"
            }`}
          >
            {t(qf.labelKey)}
          </button>
        ))}
      </div>

      {/* Search */}
      <div className="flex gap-1">
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          placeholder={t("globe3d.globe.searchPlaceholder")}
          className="flex-1 min-w-0 rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
        />
      </div>

      {/* Data source */}
      <div>
        <label htmlFor="data-source" className="block text-xs font-medium text-text-secondary mb-1">
          {t("globe3d.globe.dataSource")}
        </label>
        <select
          id="data-source"
          value={dataSource}
          onChange={(e) => setDataSource(e.target.value as DataSource)}
          className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
        >
          <option value="celestrak">{t("globe3d.globe.sourceCelestrak")}</option>
          <option value="spacetrack">{t("globe3d.globe.sourceSpacetrack")}</option>
          <option value="custom">{t("globe3d.globe.sourceCustom")}</option>
        </select>
        {dataSource === "spacetrack" && (
          <p className="text-xs text-amber-400 mt-1">{t("globe3d.globe.spacetrackCredentials")}</p>
        )}
      </div>

      <CategorySelector value={category} onChange={setCategory} />

      {/* Object type filter */}
      <div>
        <label htmlFor="object-type" className="block text-xs font-medium text-text-secondary mb-1">
          {t("globe3d.globe.objectType")}
        </label>
        <select
          id="object-type"
          value={objectType}
          onChange={(e) => setObjectType(e.target.value as ObjectType)}
          className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
        >
          <option value="all">{t("globe3d.globe.typeAll")}</option>
          <option value="payload">{t("globe3d.globe.typePayload")}</option>
          <option value="debris">{t("globe3d.globe.typeDebris")}</option>
          <option value="rocket_body">{t("globe3d.globe.typeRocketBody")}</option>
        </select>
      </div>

      {/* Altitude filter */}
      <div>
        <label htmlFor="altitude-filter" className="block text-xs font-medium text-text-secondary mb-1">
          {t("globe3d.globe.altitudeFilter")}
        </label>
        <select
          id="altitude-filter"
          value={altitudePreset}
          onChange={(e) => setAltitudePreset(e.target.value as AltitudePreset)}
          className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
        >
          <option value="all">{t("globe3d.globe.altitudeAll")}</option>
          <option value="leo">{t("globe3d.globe.altitudeLEO")}</option>
          <option value="meo">{t("globe3d.globe.altitudeMEO")}</option>
          <option value="geo">{t("globe3d.globe.altitudeGEO")}</option>
        </select>
      </div>

      {/* Max objects */}
      <div>
        <label htmlFor="max-objects" className="block text-xs font-medium text-text-secondary mb-1">
          {t("globe3d.globe.maxObjects")} ({maxObjects})
        </label>
        <input
          id="max-objects"
          type="range"
          min={100}
          max={15000}
          step={100}
          value={maxObjects}
          onChange={(e) => setMaxObjects(Number(e.target.value))}
          className="w-full accent-stellar"
        />
      </div>

      {/* Load buttons */}
      <div className="flex gap-2">
        <Button onClick={handleLoadCategory} isLoading={isGenerating} className="flex-1">
          {t("globe3d.globe.loadCategory")}
        </Button>
        <Button variant="secondary" onClick={handleLoadTracked} isLoading={isLoadingTracked} className="flex-1">
          {t("globe3d.globe.loadTracked")}
        </Button>
      </div>
    </>
  );
}
